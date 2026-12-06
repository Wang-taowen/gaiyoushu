/* 概有数 · 全站交互（v2 · 后端版）
   个人记录（收藏 / 错因 / 学习位置）走后端 API；行为统一埋点。
   账号需管理员审批发放；内容页由服务端鉴权后下发。 */
(function () {
  'use strict';

  var GYS = window.GYS || {};
  var BASE = GYS.base || '';

  /* ------------------------------------------------ 基础工具 */
  function $(sel, ctx) { return (ctx || document).querySelector(sel); }
  function $$(sel, ctx) { return Array.prototype.slice.call((ctx || document).querySelectorAll(sel)); }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function fmtDate(d) {
    var t = new Date(d);
    var p = function (n) { return (n < 10 ? '0' : '') + n; };
    return t.getFullYear() + '-' + p(t.getMonth() + 1) + '-' + p(t.getDate()) + ' ' + p(t.getHours()) + ':' + p(t.getMinutes());
  }

  /* ------------------------------------------------ 后端 API ---------------- */
  function api(path, opt) {
    opt = opt || {};
    return fetch(path, {
      method: opt.method || 'GET',
      credentials: 'same-origin',
      headers: opt.body ? { 'Content-Type': 'application/json' } : {},
      body: opt.body ? JSON.stringify(opt.body) : undefined
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (d) {
        return { status: r.status, ok: r.ok, data: d };
      });
    }).catch(function () { return { status: 0, ok: false, data: {} }; });
  }
  // 行为埋点（失败静默）
  function track(type, payload) {
    try {
      fetch('/api/event', {
        method: 'POST', credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ type: type, page: location.pathname.replace(/^.*[\\/]/, '') ? location.pathname : '/', payload: payload || null })
      });
    } catch (e) {}
  }

  var toastStack;
  function toast(msg) {
    if (!toastStack) {
      toastStack = document.createElement('div');
      toastStack.className = 'toast-stack';
      document.body.appendChild(toastStack);
    }
    var el = document.createElement('div');
    el.className = 'toast';
    el.textContent = msg;
    toastStack.appendChild(el);
    requestAnimationFrame(function () { el.classList.add('show'); });
    setTimeout(function () {
      el.classList.remove('show');
      setTimeout(function () { el.remove(); }, 300);
    }, 2600);
  }

  /* ------------------------------------------------ 账号状态 ---------------- */
  var user = null;          // {id, username, name, role}
  var favs = [];            // 内存中的收藏编号
  var mistakes = [];        // 内存中的错因

  function loginUrl() {
    var rel = currentRelPath();
    return '/login?next=' + encodeURIComponent(rel.indexOf('pages/') === 0 ? '/' + rel : '/' + rel);
  }
  function currentRelPath() {
    var path = location.pathname.replace(/\\/g, '/');
    var idx = path.lastIndexOf('/pages/');
    if (idx >= 0) return 'pages/' + path.slice(idx + 7);
    var file = path.slice(path.lastIndexOf('/') + 1) || 'index.html';
    return file;
  }
  function requireLogin(actionName) {
    if (user) return true;
    toast('请先登录，再' + (actionName || '使用个人记录'));
    setTimeout(function () { location.href = loginUrl(); }, 700);
    return false;
  }

  function renderUser() {
    var slot = $('#user-slot');
    if (!slot) return;
    if (user) {
      slot.innerHTML =
        '<span class="user-chip" title="已登录">' +
        '<span class="dot"></span><span class="sid">' + esc(user.name || user.username) + '</span>' +
        (user.role === 'admin' ? '<a class="sid" href="/admin" style="margin-left:8px">后台</a>' : '') +
        '<button class="logout" type="button" id="logout-btn">退出</button></span>';
      var lb = $('#logout-btn');
      if (lb) lb.addEventListener('click', function () {
        api('/api/logout', { method: 'POST' }).then(function () { location.href = '/login'; });
      });
    } else {
      slot.innerHTML = '<a class="btn btn-outline btn-sm" href="/login">登录</a>';
    }
  }

  /* ------------------------------------------------ 页眉 ---------------- */
  function initHeader() {
    var header = $('.site-header');
    if (header) {
      var onScroll = function () { header.classList.toggle('is-scrolled', window.scrollY > 8); };
      window.addEventListener('scroll', onScroll, { passive: true });
      onScroll();
    }
    $$('.search-mini form, .search-form-big').forEach(function (form) {
      form.addEventListener('submit', function (e) {
        e.preventDefault();
        var input = form.querySelector('input[name="q"]');
        var q = input ? input.value.trim() : '';
        if (q) track('search', { q: q, from: 'header' });
        location.href = BASE + 'search.html' + (q ? '?q=' + encodeURIComponent(q) : '');
      });
    });
    document.addEventListener('keydown', function (e) {
      var tag = (document.activeElement && document.activeElement.tagName) || '';
      if (e.key === '/' && !/INPUT|TEXTAREA|SELECT/.test(tag)) {
        var input = $('.search-mini input');
        if (input) { e.preventDefault(); input.focus(); }
      }
    });
  }

  /* ------------------------------------------------ 学习位置 ---------------- */
  function initLearningPosition() {
    var holder = $('#page-data');
    if (!holder || !user) return;
    if (holder.dataset.module === '个人记录') return;
    api('/api/position', { method: 'POST', body: {
      page: holder.dataset.page, title: holder.dataset.title,
      module: holder.dataset.module, chapter: holder.dataset.chapter
    }});
  }

  /* ------------------------------------------------ 收藏 ---------------- */
  function paintFavButtons() {
    $$('[data-fav]').forEach(function (btn) {
      var cid = btn.dataset.fav;
      var on = favs.indexOf(cid) >= 0;
      btn.classList.toggle('on', on);
      var label = btn.querySelector('.fav-label');
      if (label) label.textContent = on ? '已收藏 · ' + cid : '收藏';
    });
  }
  function toggleFav(cid) {
    if (!requireLogin('收藏')) return;
    var on = favs.indexOf(cid) >= 0;
    var call = on
      ? api('/api/favorites/' + encodeURIComponent(cid), { method: 'DELETE' })
      : api('/api/favorites', { method: 'POST', body: { cid: cid } });
    call.then(function (r) {
      if (r.ok && r.data.favorites) { favs = r.data.favorites; paintFavButtons(); renderFavoritesPage(); updateHubStats();
        toast(on ? '已取消收藏' : '已加入收藏'); }
    });
  }
  function initFavorites() {
    $$('[data-fav]').forEach(function (btn) {
      btn.addEventListener('click', function () { toggleFav(btn.dataset.fav); });
    });
    paintFavButtons();
  }

  /* ------------------------------------------------ 错因 ---------------- */
  function contentUrl(cid) {
    var page = (GYS.pageOf || {})[cid];
    return page ? BASE + 'pages/' + page + '.html' : '#';
  }
  function contentTitle(cid) { return (GYS.contents && GYS.contents[cid] || {}).title || cid; }

  function renderMistakes(root) {
    if (!root) return;
    if (!mistakes.length) {
      root.innerHTML = '<div class="empty-state" style="padding:36px 20px">' +
        '<h3>还没有错因记录</h3><p>在例题、练习或试题页点击「记录错因」，写下错的步骤与对应讲解编号。</p></div>';
      return;
    }
    root.innerHTML = mistakes.map(function (m) {
      return '<div class="mistake-item" data-id="' + esc(m.id) + '">' +
        '<div class="mi-head"><span class="mi-ch">' + esc(m.chapter || '') + '</span>' +
        '<span class="mi-tag ' + (m.done ? 'done' : '') + '">' + (m.done ? '已重做' : '待重做') + '</span>' +
        '<span class="mi-ch">' + esc(fmtDate(m.created_at)) + '</span>' +
        '<span class="mi-actions">' +
        '<button class="mini-btn" data-mi-toggle="' + esc(m.id) + '">' + (m.done ? '标记未重做' : '标记已重做') + '</button>' +
        '<button class="mini-btn" data-mi-del="' + esc(m.id) + '">删除</button></span></div>' +
        '<div class="mi-step">' + esc(m.step) + '</div>' +
        '<div class="mi-meta"><span>类型：' + esc(m.kind || '未注明') + '</span>' +
        (m.cid ? '<span>对应讲解：<a class="cid-link" href="' + esc(contentUrl(m.cid)) + '">' + esc(m.cid) + ' ' + esc(contentTitle(m.cid)) + '</a></span>' : '') +
        '</div></div>';
    }).join('');
  }
  function refreshMistakes() {
    return api('/api/mistakes').then(function (r) {
      if (r.ok && r.data.mistakes) mistakes = r.data.mistakes;
      renderMistakes($('#mistake-list'));
      renderReviewList();
      updateHubStats();
    });
  }
  function initMistakeDialog() {
    var dlg = $('#mistake-dialog');
    if (!dlg) return;
    var form = $('#mistake-form');
    $$('[data-mistake-open]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        if (!requireLogin('记录错因')) return;
        form.reset();
        var page = $('#page-data');
        $('#mf-chapter').value = page ? (page.dataset.chapter || '') : '';
        var cid = btn.dataset.mistakeOpen;
        if (cid) { var sel = $('#mf-cid'); if (sel) sel.value = cid; }
        if (typeof dlg.showModal === 'function') dlg.showModal(); else dlg.setAttribute('open', '');
      });
    });
    var close = $('#mistake-close');
    if (close) close.addEventListener('click', function () { dlg.close(); });
    dlg.addEventListener('click', function (e) { if (e.target === dlg) dlg.close(); });
    if (form) form.addEventListener('submit', function (e) {
      e.preventDefault();
      var step = $('#mf-step').value.trim();
      if (!step) { toast('请写下错的步骤'); $('#mf-step').focus(); return; }
      api('/api/mistakes', { method: 'POST', body: {
        chapter: $('#mf-chapter').value, step: step,
        cid: $('#mf-cid') ? $('#mf-cid').value : '',
        kind: ($('input[name="mf-kind"]:checked') || {}).value || ''
      }}).then(function (r) {
        if (r.ok) { dlg.close(); toast('已保存错因'); refreshMistakes(); }
        else toast(r.data.error || '保存失败');
      });
    });
    var listRoot = $('#mistake-list');
    if (listRoot) {
      listRoot.addEventListener('click', function (e) {
        var t = e.target.closest('button');
        if (!t) return;
        if (t.dataset.miDel) {
          api('/api/mistakes/' + t.dataset.miDel, { method: 'DELETE' }).then(function () { toast('已删除这条错因'); refreshMistakes(); });
        } else if (t.dataset.miToggle) {
          api('/api/mistakes/' + t.dataset.miToggle + '/toggle', { method: 'POST' }).then(refreshMistakes);
        }
      });
    }
  }

  /* ------------------------------------------------ 收藏 / 位置页 ---------------- */
  function renderFavoritesPage() {
    var root = $('#fav-list');
    if (!root) return;
    if (!favs.length) {
      root.innerHTML = '<div class="empty-state" style="padding:36px 20px">' +
        '<h3>还没有收藏</h3><p>在任意内容页点击「收藏」，只保存内容编号。</p>' +
        '<a class="btn btn-outline btn-sm" href="' + BASE + 'search.html">去检索内容</a></div>';
      return;
    }
    root.innerHTML = '<div class="fav-grid">' + favs.map(function (cid) {
      var c = (GYS.contents && GYS.contents[cid]) || {};
      return '<div class="fav-card">' +
        '<button class="fc-del" data-fav-del="' + esc(cid) + '" title="取消收藏">×</button>' +
        '<div class="fc-id">' + esc(cid) + ' · ' + esc(c.type || '') + '</div>' +
        '<div class="fc-title"><a href="' + esc(contentUrl(cid)) + '">' + esc(c.title || cid) + '</a></div>' +
        '<div class="fc-sum">' + esc(c.summary || '') + '</div></div>';
    }).join('') + '</div>';
  }
  function initFavoritesPage() {
    var root = $('#fav-list');
    if (root) {
      renderFavoritesPage();
      root.addEventListener('click', function (e) {
        var t = e.target.closest('[data-fav-del]');
        if (!t) return;
        api('/api/favorites/' + encodeURIComponent(t.dataset.favDel), { method: 'DELETE' }).then(function (r) {
          if (r.ok) { favs = r.data.favorites || []; renderFavoritesPage(); paintFavButtons(); updateHubStats(); toast('已取消收藏'); }
        });
      });
    }
    var posRoot = $('#position-card');
    if (posRoot) {
      if (!user) { posRoot.innerHTML = '<p class="related-empty">登录后可查看学习位置。</p>'; }
      else api('/api/position').then(function (r) {
        var p = r.data.position;
        if (!p) { posRoot.innerHTML = '<p class="related-empty">还没有记录。打开任意内容页后会自动记录。</p>'; return; }
        posRoot.innerHTML = '<div class="position-card"><div class="pc-body">' +
          '<div class="pc-k">上次停在 · ' + esc(p.module) + ' · ' + esc(p.chapter) + '</div>' +
          '<div class="pc-title"><span class="no">' + esc(p.page) + '</span>' + esc(p.title) + '</div></div>' +
          '<a class="btn btn-primary btn-sm" href="' + BASE + 'pages/' + esc(p.page) + '.html">继续学习 →</a></div>';
      });
    }
    var clearBtn = $('#fav-clear');
    if (clearBtn) clearBtn.addEventListener('click', function () {
      if (!user) return;
      if (!confirm('清空本人收藏？')) return;
      api('/api/favorites', { method: 'DELETE' }).then(function () { favs = []; renderFavoritesPage(); paintFavButtons(); updateHubStats(); toast('已清空收藏'); });
    });
  }

  /* ------------------------------------------------ 考前回访清单（接真实错因） ---------------- */
  function renderReviewList() {
    var root = $('#review-list');
    if (!root) return;
    if (!user) { root.innerHTML = '<p class="related-empty">登录后可查看你的回访清单。</p>'; return; }
    var open = mistakes.filter(function (m) { return !m.done; });
    var done = mistakes.length - open.length;
    var pct = mistakes.length ? Math.round(done / mistakes.length * 100) : 0;
    var fill = $('#chk-fill'), text = $('#chk-text');
    if (fill) fill.style.width = pct + '%';
    if (text) text.textContent = done + ' / ' + mistakes.length + ' 已订正';
    if (!mistakes.length) {
      root.innerHTML = '<div class="empty-state" style="padding:30px 20px"><h3>还没有错因</h3>' +
        '<p>做题时点「记录错因」，这里会自动列出需要重做的条目。</p></div>';
      return;
    }
    if (!open.length) {
      root.innerHTML = '<div class="empty-state" style="padding:30px 20px"><h3>全部已订正 🎉</h3>' +
        '<p>当前没有待重做的错因。考前可再回看公式汇编与往年题。</p></div>';
      return;
    }
    // 按章节分组，期中(第一~四章)在前
    var order = { '第一章':1,'第二章':2,'第三章':3,'第四章':4,'期中':5,'第五章':6,'第六章':7,'第七章':8,'期末':9 };
    open.sort(function (a, b) { return (order[a.chapter]||99) - (order[b.chapter]||99); });
    root.innerHTML = '<div class="checklist">' + open.map(function (m) {
      return '<div class="check-item" data-id="' + esc(m.id) + '">' +
        '<span class="check-ch">' + esc(m.chapter || '未分章') + '</span>' +
        '<span class="check-text">' + esc(m.step) +
        (m.cid ? ' <a class="cid-link" href="' + esc(contentUrl(m.cid)) + '">↗ ' + esc(m.cid) + '</a>' : '') + '</span>' +
        '<button class="mini-btn" data-review-done="' + esc(m.id) + '">标记已重做</button></div>';
    }).join('') + '</div>';
  }
  function initReview() {
    var root = $('#review-list');
    if (!root) return;
    renderReviewList();
    root.addEventListener('click', function (e) {
      var b = e.target.closest('[data-review-done]');
      if (!b) return;
      api('/api/mistakes/' + b.dataset.reviewDone + '/toggle', { method: 'POST' }).then(function () { toast('已标记重做'); refreshMistakes(); });
    });
  }

  /* ------------------------------------------------ 个人记录中心统计 ---------------- */
  function updateHubStats() {
    if (!$('#hub-stats')) return;
    var open = mistakes.filter(function (m) { return !m.done; }).length;
    var sf = $('#stat-fav'); if (sf) sf.textContent = user ? favs.length : 0;
    var sm = $('#stat-mis'); if (sm) sm.textContent = user ? mistakes.length : 0;
    var so = $('#stat-open'); if (so) so.textContent = user ? open : 0;
    var sc = $('#stat-chk'); if (sc) sc.textContent = user ? (mistakes.length - open) + ' / ' + mistakes.length : '0 / 0';
    var gate = $('#hub-gate'), body = $('#hub-body');
    if (gate && body) { gate.hidden = !!user; body.hidden = !user; }
  }
  function initPersonalGate() {
    var gate = $('#personal-gate'), body = $('#personal-body');
    if (gate && body) { gate.hidden = !!user; body.hidden = !user; }
    updateHubStats();
  }

  /* ------------------------------------------------ 首页继续学习 ---------------- */
  function initContinue() {
    var title = $('#home-continue-title'), desc = $('#home-continue-desc'), link = $('#home-continue-link');
    if (!title || !desc || !link) return;
    if (!user) return;
    api('/api/position').then(function (r) {
      var pos = r.data.position;
      if (!pos || !pos.page) return;
      title.innerHTML = '<span class="no">' + esc(pos.page) + '</span>' + esc(pos.title || '继续上次内容');
      desc.textContent = '上次停在 ' + (pos.module || '') + ' · ' + (pos.chapter || '');
      link.setAttribute('href', BASE + 'pages/' + esc(pos.page) + '.html');
      link.textContent = '继续 →';
    });
  }

  /* ------------------------------------------------ 通用筛选（列表页） ---------------- */
  function facetValuesFromData(data, key) {
    var map = {};
    data.forEach(function (c) { var v = c[key]; if (v == null || v === '') return; map[v] = (map[v] || 0) + 1; });
    return map;
  }
  function initListFilters() {
    var root = $('#list-root');
    if (!root) return;
    var cards = $$('.content-card', root);
    var state = { chapter: [], knowledge: [], type: [], difficulty: [], audience: [] };
    var inputs = $$('.facet-item input[data-facet]');
    var getCardVals = function (card, key) { return (card.getAttribute('data-' + key) || '').split('|').filter(Boolean); };
    var match = function (card) {
      return Object.keys(state).every(function (key) {
        var want = state[key];
        if (!want.length) return true;
        return want.some(function (w) { return getCardVals(card, key).indexOf(w) >= 0; });
      });
    };
    var apply = function (updateUrl) {
      var visible = 0;
      cards.forEach(function (card) { var ok = match(card); card.classList.toggle('is-hidden', !ok); if (ok) visible++; });
      var count = $('#result-count b'); if (count) count.textContent = visible;
      var empty = $('#list-empty'); if (empty) empty.hidden = visible !== 0;
      var active = $('#active-filters');
      if (active) {
        var chips = [];
        Object.keys(state).forEach(function (key) { state[key].forEach(function (v) {
          chips.push('<span class="filter-chip">' + esc(v) + '<button type="button" data-remove-facet="' + key + '" data-value="' + esc(v) + '" aria-label="移除筛选">×</button></span>');
        });});
        active.innerHTML = chips.join('');
      }
      var clear = $('#filter-clear');
      if (clear) clear.style.visibility = Object.keys(state).some(function (k) { return state[k].length; }) ? 'visible' : 'hidden';
      if (updateUrl) {
        try {
          var p = new URLSearchParams();
          Object.keys(state).forEach(function (key) { state[key].forEach(function (v) { p.append(key, v); }); });
          history.replaceState(null, '', location.pathname + (p.toString() ? '?' + p.toString() : ''));
        } catch (e) {}
      }
    };
    var syncFromInputs = function () {
      state = { chapter: [], knowledge: [], type: [], difficulty: [], audience: [] };
      inputs.forEach(function (inp) { if (inp.checked) state[inp.dataset.facet].push(inp.value); });
    };
    try {
      var params = new URLSearchParams(location.search);
      inputs.forEach(function (inp) { if (params.getAll(inp.dataset.facet).indexOf(inp.value) >= 0) inp.checked = true; });
    } catch (e) {}
    syncFromInputs(); apply(false);
    inputs.forEach(function (inp) { inp.addEventListener('change', function () { syncFromInputs(); apply(true); }); });
    var clear = $('#filter-clear');
    if (clear) clear.addEventListener('click', function () { inputs.forEach(function (i) { i.checked = false; }); syncFromInputs(); apply(true); });
    var active = $('#active-filters');
    if (active) active.addEventListener('click', function (e) {
      var b = e.target.closest('[data-remove-facet]'); if (!b) return;
      inputs.forEach(function (inp) { if (inp.dataset.facet === b.dataset.removeFacet && inp.value === b.dataset.value) inp.checked = false; });
      syncFromInputs(); apply(true);
    });
    var toggle = $('#filter-toggle'), drawer = $('#filter-drawer');
    if (toggle && drawer) {
      toggle.addEventListener('click', function () { drawer.classList.add('open'); });
      $$('.filter-drawer-close, #filter-done').forEach(function (b) { b.addEventListener('click', function () { drawer.classList.remove('open'); }); });
    }
  }

  /* ------------------------------------------------ 检索 ---------------- */
  function normalize(s) { return String(s || '').toLowerCase().replace(/\s+/g, ''); }
  function resolveQuery(raw) {
    var q = String(raw || '').trim();
    if (!q) return { q: '', effective: '' };
    var vocab = GYS.vocab || [];
    for (var i = 0; i < vocab.length; i++) {
      var v = vocab[i];
      if (v.term === q) return { q: q, effective: q, note: '' };
      for (var j = 0; j < (v.variants || []).length; j++) {
        if (v.variants[j] === q) return { q: q, effective: v.term, note: '已按优选术语「' + v.term + '」检索（你输入的是「' + q + '」）' };
      }
    }
    return { q: q, effective: q, note: '' };
  }
  function initSearch() {
    var root = $('#search-results');
    if (!root) return;
    var input = $('#search-input');
    var params = new URLSearchParams(location.search);
    var initial = params.get('q') || '';
    input.value = initial;
    var resolved = resolveQuery(initial);
    var state = {
      q: resolved.effective,
      chapter: params.getAll('chapter'), knowledge: params.getAll('knowledge'),
      type: params.getAll('type'), difficulty: params.getAll('difficulty'), audience: params.getAll('audience')
    };
    var contents = Object.keys(GYS.contents || {}).map(function (cid) {
      var c = GYS.contents[cid], copy = {}; for (var k in c) copy[k] = c[k]; copy.id = cid; return copy;
    });
    var termNote = $('#term-note');
    if (termNote) { if (resolved.note) { termNote.textContent = resolved.note; termNote.hidden = false; } else termNote.hidden = true; }

    var hit = function (c, q) {
      if (!q) return true;
      var hay = [c.title, c.summary, (c.keywords || []).join(''), c.knowledge, c.type, c.chapter, c.module, c.source, c.id].join(' ').toLowerCase();
      return hay.replace(/\s+/g, '').indexOf(normalize(q)) >= 0;
    };
    var bodyHit = function (c, q) {
      if (!q) return false;
      var b = (GYS.bodies && GYS.bodies[c.id]) || '';
      return b.toLowerCase().replace(/\s+/g, '').indexOf(normalize(q)) >= 0;
    };
    var termHits = function (c, q) {
      if (!q) return true;
      var syn = (GYS.synonyms || {})[q] || [];
      if (syn.length) {
        var hay = [(c.keywords || []).join(''), c.title, c.summary].join('').toLowerCase();
        return syn.some(function (s) { return hay.indexOf(normalize(s)) >= 0; });
      }
      return false;
    };
    var baseSet = function () { return contents.filter(function (c) { return hit(c, state.q) || termHits(c, state.q) || bodyHit(c, state.q); }); };
    var buildFacet = function (data, key, label, container) {
      if (!container) return;
      var values = facetValuesFromData(data, key);
      var order = GYS.facetOrder && GYS.facetOrder[key];
      var keys = Object.keys(values);
      if (order) keys.sort(function (a, b) { return order.indexOf(a) - order.indexOf(b); }); else keys.sort();
      container.innerHTML = '<div class="facet-title">' + label + '</div><div class="facet-list">' +
        keys.map(function (v) {
          var checked = state[key].indexOf(v) >= 0 ? ' checked' : '';
          return '<label class="facet-item"><input type="checkbox" data-search-facet="' + key + '" value="' + esc(v) + '"' + checked + '>' +
            '<span class="facet-box"></span><span>' + esc(v) + '</span><span class="cnt">' + values[v] + '</span></label>';
        }).join('') + '</div>';
    };
    var highlight = function (text, q) {
      if (!q) return esc(text);
      var t = esc(text || '');
      try { return t.replace(new RegExp('(' + q.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + ')', 'gi'), '<mark>$1</mark>'); } catch (e) { return t; }
    };
    var render = function (updateUrl) {
      var data = baseSet();
      var filtered = data.filter(function (c) {
        return ['chapter', 'knowledge', 'type', 'difficulty', 'audience'].every(function (key) {
          if (!state[key].length) return true;
          return state[key].indexOf(c[key]) >= 0;
        });
      });
      filtered.sort(function (a, b) {
        var at = a.title === state.q ? 0 : 1, bt = b.title === state.q ? 0 : 1;
        if (at !== bt) return at - bt;
        return a.id.localeCompare(b.id);
      });
      var countEl = $('#search-summary');
      if (countEl) countEl.innerHTML = '共 <b>' + filtered.length + '</b> 条结果' + (state.q ? ' · 关键词「<b>' + esc(state.q) + '</b>」' : ' · 全部内容');
      if (!filtered.length) {
        root.innerHTML = '<div class="empty-state"><div class="es-icon">∅</div><h3>没有找到匹配的内容</h3>' +
          '<p>可以换一个说法，或清除筛选后重试。</p>' +
          '<button class="btn btn-outline btn-sm" id="search-reset">清除筛选</button></div>';
        var reset = $('#search-reset');
        if (reset) reset.addEventListener('click', function () {
          state.chapter = []; state.knowledge = []; state.type = []; state.difficulty = []; state.audience = [];
          input.value = ''; state.q = ''; render(true);
        });
      } else {
        root.innerHTML = filtered.map(function (c) {
          var url = BASE + 'pages/' + ((GYS.pageOf || {})[c.id] || '') + '.html';
          var bodyOnly = state.q ? (bodyHit(c, state.q) && !hit(c, state.q) && !termHits(c, state.q)) : false;
          return '<a class="content-card result-card" href="' + esc(url) + '">' +
            '<div class="cc-head"><span class="cc-id">' + esc(c.id) + '</span>' +
            '<h3 class="cc-title">' + highlight(c.title, state.q) + '</h3>' +
            '<span class="cc-type"><span class="tag">' + esc(c.type) + '</span>' +
            (bodyOnly ? '<span class="tag tag-body-hit">正文命中</span>' : '') + '</span></div>' +
            '<p class="cc-abstract">' + highlight(c.summary, state.q) + '</p>' +
            '<div class="cc-meta"><span class="src">来源：' + esc(c.source) + '</span><span class="sep">·</span>' +
            '<span>难度：' + esc(c.difficulty) + '</span></div>' +
            '<span class="cc-view">查看 <span class="arr">→</span></span></a>';
        }).join('');
      }
      buildFacet(data, 'chapter', '章节', $('#sf-chapter'));
      buildFacet(data, 'knowledge', '知识点', $('#sf-knowledge'));
      buildFacet(data, 'type', '内容类型', $('#sf-type'));
      buildFacet(data, 'difficulty', '难度', $('#sf-difficulty'));
      buildFacet(data, 'audience', '适用对象', $('#sf-audience'));
      if (updateUrl) {
        try {
          var p = new URLSearchParams();
          if (state.q) p.set('q', state.q);
          ['chapter', 'knowledge', 'type', 'difficulty', 'audience'].forEach(function (k) { state[k].forEach(function (v) { p.append(k, v); }); });
          history.replaceState(null, '', location.pathname + (p.toString() ? '?' + p.toString() : ''));
        } catch (e) {}
      }
    };
    document.addEventListener('change', function (e) {
      var t = e.target; if (!t || !t.dataset.searchFacet) return;
      var key = t.dataset.searchFacet, val = t.value;
      if (t.checked) { if (state[key].indexOf(val) < 0) state[key].push(val); }
      else state[key] = state[key].filter(function (v) { return v !== val; });
      render(true);
    });
    var sidebar = $('#search-facets');
    if (sidebar) sidebar.addEventListener('click', function (e) {
      if (e.target.closest('#search-clear')) { state = { q: state.q, chapter: [], knowledge: [], type: [], difficulty: [], audience: [] }; render(true); }
    });
    var toggle = $('#filter-toggle'), drawer = $('#filter-drawer');
    if (toggle && drawer) {
      toggle.addEventListener('click', function () { drawer.classList.add('open'); });
      $$('.filter-drawer-close, #filter-done').forEach(function (b) { b.addEventListener('click', function () { drawer.classList.remove('open'); }); });
    }
    var form = $('#search-form');
    if (form) form.addEventListener('submit', function (e) {
      e.preventDefault();
      var q = input.value.trim();
      if (q) track('search', { q: q });
      var r = resolveQuery(q); state.q = r.effective;
      if (termNote) { if (r.note) { termNote.textContent = r.note; termNote.hidden = false; } else termNote.hidden = true; }
      render(true);
    });
    render(false);
  }

  /* ------------------------------------------------ 解答展开 ---------------- */
  function initSolution() {
    $$('.js-toggle-solution').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var panel = document.getElementById(btn.getAttribute('aria-controls'));
        if (!panel) return;
        var open = panel.hidden;
        panel.hidden = !open;
        btn.setAttribute('aria-expanded', open ? 'true' : 'false');
        var lbl = btn.querySelector('.btn-label'); if (lbl) lbl.textContent = open ? (btn.getAttribute('data-open-label') || '收起解析') : (btn.getAttribute('data-close-label') || '展开解析');
        var chev = btn.querySelector('.chev'); if (chev) chev.style.transform = open ? 'rotate(90deg)' : 'rotate(0deg)';
        if (open) { panel.scrollIntoView({ behavior: 'smooth', block: 'nearest' }); track('solution_expand', { id: btn.getAttribute('aria-controls') }); }
      });
    });
  }

  /* ------------------------------------------------ 音频（真实播放） ---------------- */
  function fmtTime(s) {
    if (!isFinite(s) || s < 0) s = 0;
    var m = Math.floor(s / 60), sec = Math.floor(s % 60);
    return m + ':' + (sec < 10 ? '0' : '') + sec;
  }
  function initAudio() {
    $$('.audio-player').forEach(function (box) {
      var src = box.dataset.src;
      if (!src) return;
      var playBtn = $('.ap-play', box), timeEl = $('.ap-time', box), wave = $('.waveform', box);
      var audio = new Audio(src);
      audio.preload = 'metadata';
      var BARS = 48, bars = [];
      if (wave) {
        wave.innerHTML = '';
        for (var i = 0; i < BARS; i++) { var b = document.createElement('span'); b.className = 'bar'; wave.appendChild(b); bars.push(b); }
      }
      var paint = function () {
        var dur = audio.duration || 0, cur = audio.currentTime || 0;
        if (timeEl) timeEl.textContent = fmtTime(cur) + ' / ' + fmtTime(dur);
        var ratio = dur ? cur / dur : 0, played = Math.round(ratio * BARS);
        bars.forEach(function (b, idx) { b.classList.toggle('played', idx < played); });
      };
      var setIcon = function (playing) {
        if (!playBtn) return;
        playBtn.innerHTML = playing
          ? '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M7 5h3.5v14H7zM13.5 5H17v14h-3.5z"/></svg>'
          : '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M8 5.5v13l11-6.5z"/></svg>';
      };
      if (playBtn) playBtn.addEventListener('click', function () {
        if (audio.paused) { audio.play(); track('audio_play', { src: src }); } else audio.pause();
      });
      audio.addEventListener('play', function () { setIcon(true); });
      audio.addEventListener('pause', function () { setIcon(false); });
      audio.addEventListener('ended', function () { setIcon(false); audio.currentTime = 0; paint(); });
      audio.addEventListener('timeupdate', paint);
      audio.addEventListener('loadedmetadata', paint);
      if (wave) wave.addEventListener('click', function (e) {
        if (!audio.duration) return;
        var r = wave.getBoundingClientRect();
        audio.currentTime = (e.clientX - r.left) / r.width * audio.duration;
        paint();
      });
      paint();
    });
  }

  /* ------------------------------------------------ 图片放大 ---------------- */
  function initLightbox() {
    var dlg = $('#lightbox');
    if (!dlg) return;
    var img = $('img', dlg), cap = $('.lb-cap', dlg);
    $$('img.zoomable').forEach(function (el) {
      el.addEventListener('click', function () { img.src = el.src; if (cap) cap.textContent = el.alt || ''; if (typeof dlg.showModal === 'function') dlg.showModal(); });
    });
    dlg.addEventListener('click', function (e) { if (e.target === dlg || e.target === img) dlg.close(); });
  }

  /* ------------------------------------------------ 长文目录 ---------------- */
  function initToc() {
    var toc = $('#toc'), prose = $('.prose');
    if (!toc || !prose) return;
    var heads = $$('.prose h2, .prose h3', document).filter(function (h) { return h.textContent.trim(); });
    if (heads.length < 5) { if (toc.parentElement) toc.parentElement.style.display = 'none'; return; }
    var items = heads.map(function (h, i) { if (!h.id) h.id = 'sec-' + i; return h; });
    toc.innerHTML = '<h4>本页目录</h4><ol>' + items.map(function (h) {
      var lv = h.tagName === 'H3' ? ' class="lv3"' : '';
      return '<li><a href="#' + h.id + '"' + lv + '>' + esc(h.textContent.trim()) + '</a></li>';
    }).join('') + '</ol>';
    var links = $$('a', toc), map = {};
    links.forEach(function (a) { map[a.getAttribute('href').slice(1)] = a; });
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting) { links.forEach(function (a) { a.classList.remove('on'); }); var a = map[en.target.id]; if (a) a.classList.add('on'); }
      });
    }, { rootMargin: '-20% 0px -70% 0px', threshold: 0 });
    items.forEach(function (h) { io.observe(h); });
  }

  /* ------------------------------------------------ 全局小件 ---------------- */
  function initGlobals() {
    var top = $('#back-top');
    if (top) {
      top.addEventListener('click', function () { window.scrollTo({ top: 0, behavior: 'smooth' }); });
      window.addEventListener('scroll', function () { top.classList.toggle('show', window.scrollY > 600); }, { passive: true });
    }
    var y = document.querySelector('[data-year]');
    if (y) y.textContent = new Date().getFullYear();
    // 外链点击埋点
    document.addEventListener('click', function (e) {
      var a = e.target.closest && e.target.closest('a[href^="http"]');
      if (a && a.hostname && a.hostname !== location.hostname) track('external_link', { href: a.href });
    });
  }

  /* ------------------------------------------------ 启动 ---------------- */
  function initAll() {
    initHeader();
    initLearningPosition();
    initFavorites();
    initMistakeDialog();
    initFavoritesPage();
    initReview();
    updateHubStats();
    initPersonalGate();
    initContinue();
    initListFilters();
    initSearch();
    initSolution();
    initAudio();
    initLightbox();
    initToc();
    initGlobals();
  }

  function boot() {
    api('/api/me').then(function (r) {
      user = (r.ok && r.data && r.data.authed) ? r.data : null;
      renderUser();
      var loads = [];
      if (user) {
        loads.push(api('/api/favorites').then(function (x) { if (x.ok && x.data.favorites) favs = x.data.favorites; }));
        loads.push(api('/api/mistakes').then(function (x) { if (x.ok && x.data.mistakes) mistakes = x.data.mistakes; }));
      }
      Promise.all(loads).then(initAll);
    });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();

  window.GYSUI = { toast: toast, contentUrl: contentUrl, track: track };
})();
