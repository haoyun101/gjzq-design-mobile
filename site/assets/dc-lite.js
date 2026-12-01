/* dc-lite.js — 国金 DS 可视化站静态部署用的轻量运行时
 * 支持画布 .dc.html 用到的语法:{{ path }} 文本 / 属性插值、sc-if、sc-for、dc-import、
 * onClick / onInput / onPointer* 事件、class Component extends DCLogic(state / setState / props / 生命周期)。
 * 渲染 = 生成轻量虚拟树 → 按位置对比更新真实 DOM(保留焦点与指针捕获);不含插值的子树整块复用。
 */
(function () {
  'use strict';
  var HOLE = /\{\{\s*([^}]+?)\s*\}\}/g;
  var WHOLE = /^\s*\{\{\s*([^}]+?)\s*\}\}\s*$/;
  var defs = {};

  function lookup(path, scope) {
    path = path.trim();
    if (path === 'true') return true;
    if (path === 'false') return false;
    if (path === 'null') return null;
    if (/^-?\d+(\.\d+)?$/.test(path)) return +path;
    if (/^(['"]).*\1$/.test(path)) return path.slice(1, -1);
    var parts = path.split('.'), v;
    for (var i = scope.length - 1; i >= 0; i--) {
      if (scope[i] && Object.prototype.hasOwnProperty.call(scope[i], parts[0])) { v = scope[i][parts[0]]; break; }
    }
    for (var j = 1; j < parts.length && v != null; j++) v = v[parts[j]];
    return v;
  }
  function interp(str, scope) {
    return str.replace(HOLE, function (_, p) { var v = lookup(p, scope); return v == null ? '' : String(v); });
  }

  /* ---------- 模板预处理:标出静态子树 ---------- */
  var sid = 0;
  function isStatic(n) {
    if (n.nodeType === 3) return n.nodeValue.indexOf('{{') < 0;
    if (n.nodeType !== 1) return true;
    var t = n.localName;
    if (t === 'sc-if' || t === 'sc-for' || t === 'dc-import' || t === 'helmet') return false;
    for (var i = 0; i < n.attributes.length; i++) {
      var a = n.attributes[i];
      if (a.value.indexOf('{{') >= 0 || /^on/i.test(a.name)) return false;
    }
    for (var c = n.firstChild; c; c = c.nextSibling) if (!isStatic(c)) return false;
    return true;
  }
  function prep(n) {
    if (n.nodeType === 1 || n.nodeType === 11) {
      for (var c = n.firstChild; c; c = c.nextSibling) {
        if (c.nodeType === 1 && isStatic(c)) c.__sid = ++sid; else prep(c);
      }
    }
  }

  /* ---------- 模板 → 虚拟节点 ---------- */
  function build(n, scope, out, comp) {
    for (var c = n.firstChild; c; c = c.nextSibling) {
      if (c.nodeType === 3) { out.push({ t: 3, v: c.nodeValue.indexOf('{{') < 0 ? c.nodeValue : interp(c.nodeValue, scope) }); continue; }
      if (c.nodeType !== 1) continue;
      if (c.__sid) { out.push({ t: 's', sid: c.__sid, tpl: c }); continue; }
      var tag = c.localName;
      if (tag === 'helmet') continue;
      if (tag === 'sc-if') {
        var m = WHOLE.exec(c.getAttribute('value') || '');
        if (m && lookup(m[1], scope)) build(c, scope, out, comp);
        continue;
      }
      if (tag === 'sc-for') {
        var lm = WHOLE.exec(c.getAttribute('list') || ''), list = lm ? lookup(lm[1], scope) : null, as = c.getAttribute('as') || 'item';
        (list || []).forEach(function (it, idx) { var s = {}; s[as] = it; s.$index = idx; build(c, scope.concat([s]), out, comp); });
        continue;
      }
      if (tag === 'dc-import') {
        var props = {}, name = c.getAttribute('name');
        for (var i = 0; i < c.attributes.length; i++) {
          var a = c.attributes[i];
          if (a.name === 'name' || a.name.indexOf('hint-') === 0) continue;
          var wm = WHOLE.exec(a.value), key = a.name.replace(/-([a-z])/g, function (_, x) { return x.toUpperCase(); });
          props[key] = wm ? lookup(wm[1], scope) : interp(a.value, scope);
        }
        out.push({ t: 'c', name: name, props: props });
        continue;
      }
      var el = { t: 1, tag: tag, ns: c.namespaceURI, attrs: {}, on: {}, kids: [] };
      for (var k = 0; k < c.attributes.length; k++) {
        var at = c.attributes[k], nm = at.name, val = at.value, w = WHOLE.exec(val);
        if (/^on/i.test(nm)) { if (w) { var fn = lookup(w[1], scope); if (typeof fn === 'function') el.on[nm.slice(2).toLowerCase()] = fn; } continue; }
        if (w) {
          var rv = lookup(w[1], scope);
          if (rv === false || rv == null) continue;
          el.attrs[nm] = rv === true ? '' : String(rv);
        } else el.attrs[nm] = val.indexOf('{{') < 0 ? val : interp(val, scope);
      }
      build(c, scope, el.kids, comp);
      out.push(el);
    }
    return out;
  }

  /* ---------- 虚拟节点 → 真实 DOM ---------- */
  function create(v) {
    if (v.t === 3) return document.createTextNode(v.v);
    if (v.t === 's') { var s = document.importNode(v.tpl, true); s.__sid = v.sid; return s; }
    if (v.t === 'c') {
      var host = document.createElement('div'); host.style.display = 'contents'; host.__c = v.name;
      mountInto(host, v.name, v.props); return host;
    }
    var el = v.ns && v.ns !== 'http://www.w3.org/1999/xhtml' ? document.createElementNS(v.ns, v.tag) : document.createElement(v.tag);
    el.__on = {};
    patchEl(el, v);
    v.kids.forEach(function (k) { el.appendChild(create(k)); });
    return el;
  }
  function patchEl(el, v) {
    var old = el.__attrs || {};
    for (var a in old) if (!(a in v.attrs)) el.removeAttribute(a);
    for (var b in v.attrs) {
      if (old[b] !== v.attrs[b]) {
        try { el.setAttribute(b, v.attrs[b]); } catch (e) {}
        if (b === 'value' && 'value' in el && el.value !== v.attrs[b]) el.value = v.attrs[b];
      }
    }
    el.__attrs = v.attrs;
    var on = el.__on || (el.__on = {}), h = el.__h || (el.__h = {});
    Object.keys(h).forEach(function (t) { if (!v.on[t]) { el.removeEventListener(t, h[t]); delete h[t]; } });
    Object.keys(v.on).forEach(function (t) {
      on[t] = v.on[t];
      if (!h[t]) { h[t] = function (e) { if (el.__on[t]) el.__on[t](e); }; el.addEventListener(t, h[t]); }
    });
  }
  function same(d, v) {
    if (v.t === 3) return d.nodeType === 3;
    if (v.t === 's') return d.__sid === v.sid;
    if (v.t === 'c') return d.__c === v.name;
    return d.nodeType === 1 && d.__on && d.localName === v.tag && d.__sid == null;
  }
  function morph(parent, vkids) {
    var i = 0, d = parent.firstChild;
    for (; i < vkids.length; i++) {
      var v = vkids[i];
      if (d && same(d, v)) {
        if (v.t === 3) { if (d.nodeValue !== v.v) d.nodeValue = v.v; }
        else if (v.t === 'c') { d.__inst.props = v.props; d.__inst.__render(); }
        else if (v.t === 1) { patchEl(d, v); morph(d, v.kids); }
        d = d.nextSibling;
      } else {
        var n = create(v);
        parent.insertBefore(n, d || null);
        if (d) { var nx = d.nextSibling; parent.removeChild(d); d = nx; }
      }
    }
    while (d) { var r = d.nextSibling; parent.removeChild(d); d = r; }
  }

  /* ---------- 组件 ---------- */
  function DCLogic(props) { this.props = props || {}; this.state = {}; }
  DCLogic.prototype.setState = function (o) {
    var self = this;
    this.state = Object.assign({}, this.state, typeof o === 'function' ? o(this.state) : o);
    if (!this.__q) { this.__q = true; (window.requestAnimationFrame || setTimeout)(function () { self.__q = false; self.__render(); }); }
  };
  DCLogic.prototype.forceUpdate = function () { this.__render(); };
  window.DCLogic = DCLogic;

  function mountInto(host, name, props) {
    var d = defs[name], inst = new d.cls(props);
    inst.__render = function () { var vals = inst.renderVals ? inst.renderVals() : {}; morph(host, build(d.tpl, [vals], [], inst)); };
    host.__inst = inst;
    inst.__render();
    if (inst.componentDidMount) setTimeout(function () { inst.componentDidMount(); }, 0);
    return inst;
  }

  window.DC = {
    define: function (name, cls, tplId) {
      var t = document.getElementById(tplId).content; prep(t); defs[name] = { cls: cls, tpl: t };
    },
    mount: function (name, host) { return mountInto(host, name, {}); }
  };
})();
