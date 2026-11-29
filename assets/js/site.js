/* 概有数 · 全站交互
   纯静态实现：检索、筛选、登录、收藏、错因、回访清单、学习位置
   数据保存在浏览器 localStorage，不使用后端。 */
(function () {
  'use strict';

  var GYS = window.GYS || {};
  var BASE = GYS.base || '';
  var LS_PREFIX = 'gys:';

  /* ------------------------------------------------ 基础工具 */
  function $(sel, ctx) { return (ctx || document).querySelector(sel); }
  function $$(sel, ctx) { return Array.prototype.slice.call((ctx || document).querySelectorAll(sel)); }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function store(key, val) {
    try {
      if (val === undefined) {
        var raw = localStorage.getItem(LS_PREFIX + key);
        return raw ? JSON.parse(raw) : null;
      }
      localStorage.setItem(LS_PREFIX + key, JSON.stringify(val));
      return val;
    } catch (e) { return null; }
  }
  function drop(key) { try { localStorage.removeItem(LS_PREFIX + key); } catch (e) {} }
  function uid() { return Date.now().toString(36) + Math.random().toString(36).slice(2, 7); }
  function fmtDate(d) {
    var t = new Date(d);
    var p = function (n) { return (n < 10 ? '0' : '') + n; };
    return t.getFullYear() + '-' + p(t.getMonth() + 1) + '-' + p(t.getDate()) + ' ' + p(t.getHours()) + ':' + p(t.getMinutes());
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

  /* ------------------------------------------------ 账号 */
  var user = store('user');
  function authChanged() { document.dispatchEvent(new CustomEvent('gys:authchange')); }
  function saveUser(u) { user = u; store('user', u); renderUser(); authChanged(); }
  function logout() {
    user = null; drop('user'); renderUser();
    authChanged();
    toast('已退出登录');
  }
  function loginUrl() {
    var next = location.pathname.replace(/^.*[\\/]/, '');
    // 使用当前文档相对于站点根的位置，保证 file:// 下也可跳转
    var rel = currentRelPath();
    return BASE + 'login.html?next=' + encodeURIComponent(rel);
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
        '<span class="dot"></span><span class="sid">' + esc(user.sid) + '</span>' +
        '<button class="logout" type="button" id="logout-btn">退出</button></span>';
      var lb = $('#logout-btn');
      if (lb) lb.addEventListener('click', logout);
    } else {
      slot.innerHTML = '<a class="btn btn-outline btn-sm" href="' + esc(BASE + 'login.html') + '">登录</a>';
    }
  }

  /* ------------------------------------------------ 页眉 */
  function initHeader() {
    renderUser();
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

  /* ------------------------------------------------ 学习位置 */
  function initLearningPosition() {
    var holder = $('#page-data');
    if (!holder) return;
    if (!user) return;
    if (holder.dataset.module === '个人记录') return;
    var rec = {
      page: holder.dataset.page,
      title: holder.dataset.title,
      module: holder.dataset.module,
      chapter: holder.dataset.chapter,
      at: Date.now()
    };
    var prev = store('pos:' + user.sid);
    if (!prev || prev.page !== rec.page) store('pos:' + user.sid, rec);
  }

  /* ------------------------------------------------ 收藏 */
  function favKey() { return user ? 'fav:' + user.sid : null; }
  function getFavs() { var k = favKey(); return (k && store(k)) || []; }
  function isFav(cid) { return getFavs().indexOf(cid) >= 0; }
  function toggleFav(cid) {
    if (!requireLogin('收藏')) return false;
    var key = favKey();
    var list = getFavs();
    var i = list.indexOf(cid);
    if (i >= 0) list.splice(i, 1); else list.unshift(cid);
    store(key, list);
    $$('[data-fav="' + cid + '"]').forEach(function (btn) {
      btn.classList.toggle('on', list.indexOf(cid) >= 0);
      var label = btn.querySelector('.fav-label');
      if (label) label.textContent = list.indexOf(cid) >= 0 ? '已收藏 · ' + cid : '收藏';
    });
    toast(list.indexOf(cid) >= 0 ? '已加入收藏' : '已取消收藏');
    document.dispatchEvent(new CustomEvent('gys:favchange'));
    return true;
  }
  function initFavorites() {
    $$('[data-fav]').forEach(function (btn) {
      var cid = btn.dataset.fav;
      btn.classList.toggle('on', !!user && isFav(cid));
      var label = btn.querySelector('.fav-label');
      if (label) label.textContent = (user && isFav(cid)) ? '已收藏 · ' + cid : '收藏';
      btn.addEventListener('click', function () { toggleFav(cid); });
    });
  }

  /* ------------------------------------------------ 错因 */
  function mistakeKey() { return user ? 'mistakes:' + user.sid : null; }
  function getMistakes() { var k = mistakeKey(); return (k && store(k)) || []; }
  function saveMistake(rec) {
    var key = mistakeKey();
    var list = getMistakes();
    rec.id = uid();
    rec.at = Date.now();
    rec.done = false;
    list.unshift(rec);
    store(key, list);
    document.dispatchEvent(new CustomEvent('gys:mistakeschange'));
    return rec;
  }
  function renderMistakes(root) {
    var list = getMistakes();
    if (!root) return;
    if (!list.length) {
      root.innerHTML = '<div class="empty-state" style="padding:36px 20px">' +
        '<h3>还没有错因记录</h3><p>在例题、练习或试题页点击「记录错因」，只需写下错的步骤与对应讲解编号。</p></div>';
      return;
    }
    root.innerHTML = list.map(function (m) {
      return '<div class="mistake-item" data-id="' + esc(m.id) + '">' +
        '<div class="mi-head"><span class="mi-ch">' + esc(m.chapter || '') + '</span>' +
        '<span class="mi-tag ' + (m.done ? 'done' : '') + '">' + (m.done ? '已重做' : '待重做') + '</span>' +
        '<span class="mi-ch">' + esc(fmtDate(m.at)) + '</span>' +
        '<span class="mi-actions">' +
        '<button class="mini-btn" data-mi-toggle="' + esc(m.id) + '">' + (m.done ? '标记未重做' : '标记已重做') + '</button>' +
        '<button class="mini-btn" data-mi-del="' + esc(m.id) + '">删除</button></span></div>' +
        '<div class="mi-step">' + esc(m.step) + '</div>' +
        '<div class="mi-meta"><span>类型：' + esc(m.kind || '未注明') + '</span>' +
        (m.cid ? '<span>对应讲解：<a class="cid-link" href="' + esc(contentUrl(m.cid)) + '">' + esc(m.cid) + ' ' + esc(contentTitle(m.cid)) + '</a></span>' : '') +
        '</div></div>';
    }).join('');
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
        if (cid) {
          var sel = $('#mf-cid');
          if (sel) sel.value = cid;
        }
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
      saveMistake({
        chapter: $('#mf-chapter').value,
        step: step,
        cid: $('#mf-cid') ? $('#mf-cid').value : '',
        kind: ($('input[name="mf-kind"]:checked') || {}).value || ''
      });
      dlg.close();
      toast('已保存错因，仅本人可见');
      renderMistakes($('#mistake-list'));
    });
    dlg.addEventListener('close', function () {
      renderMistakes($('#mistake-list'));
      updateHubStats();
    });
    var listRoot = $('#mistake-list');
    if (listRoot) {
      renderMistakes(listRoot);
      listRoot.addEventListener('click', function (e) {
        var t = e.target.closest('button');
        if (!t) return;
        if (t.dataset.miDel) {
          var list = getMistakes().filter(function (m) { return m.id !== t.dataset.miDel; });
          store(mistakeKey(), list);
          renderMistakes(listRoot);
          toast('已删除这条错因');
        } else if (t.dataset.miToggle) {
          var l2 = getMistakes().map(function (m) {
            if (m.id === t.dataset.miToggle) m.done = !m.done;
            return m;
          });
          store(mistakeKey(), l2);
          renderMistakes(listRoot);
        }
        updateHubStats();
      });
    }
  }

  /* ------------------------------------------------ 收藏 / 位置页 */
  function contentUrl(cid) {
    var page = (GYS.pageOf || {})[cid];
    return page ? BASE + 'pages/' + page + '.html' : '#';
  }
  function contentTitle(cid) { return (GYS.contents[cid] || {}).title || cid; }

  function initFavoritesPage() {
    var root = $('#fav-list');
    if (!root) return;
    var render = function () {
      var list = user ? getFavs() : [];
      if (!list.length) {
        root.innerHTML = '<div class="empty-state" style="padding:36px 20px">' +
          '<h3>还没有收藏</h3><p>在任意内容页点击「收藏」，只保存内容编号，不复制文件。</p>' +
          '<a class="btn btn-outline btn-sm" href="' + BASE + 'search.html">去检索内容</a></div>';
        return;
      }
      root.innerHTML = '<div class="fav-grid">' + list.map(function (cid) {
        var c = GYS.contents[cid] || {};
        return '<div class="fav-card">' +
          '<button class="fc-del" data-fav-del="' + esc(cid) + '" title="取消收藏">×</button>' +
          '<div class="fc-id">' + esc(cid) + ' · ' + esc(c.type || '') + '</div>' +
          '<div class="fc-title"><a href="' + esc(contentUrl(cid)) + '">' + esc(c.title || cid) + '</a></div>' +
          '<div class="fc-sum">' + esc(c.summary || '') + '</div></div>';
      }).join('') + '</div>';
    };
    render();
    root.addEventListener('click', function (e) {
      var t = e.target.closest('[data-fav-del]');
      if (!t) return;
      var cid = t.dataset.favDel;
      var list = getFavs().filter(function (x) { return x !== cid; });
      store(favKey(), list);
      render();
      updateHubStats();
      toast('已取消收藏');
    });
    document.addEventListener('gys:favchange', render);

    var posRoot = $('#position-card');
    if (posRoot) {
      var renderPos = function () {
        if (!user) { posRoot.innerHTML = '<p class="related-empty">登录后可查看学习位置。</p>'; return; }
        var p = store('pos:' + user.sid);
        if (!p) { posRoot.innerHTML = '<p class="related-empty">还没有记录。打开任意内容页后会自动记录。</p>'; return; }
        posRoot.innerHTML = '<div class="position-card"><div class="pc-body">' +
          '<div class="pc-k">上次停在 · ' + esc(p.module) + ' · ' + esc(p.chapter) + '</div>' +
          '<div class="pc-title"><span class="no">' + esc(p.page) + '</span>' + esc(p.title) + '</div></div>' +
          '<a class="btn btn-primary btn-sm" href="' + BASE + 'pages/' + esc(p.page) + '.html">继续学习 →</a></div>';
      };
      renderPos();
      document.addEventListener('gys:poschange', renderPos);
    }
    var clearBtn = $('#fav-clear');
    if (clearBtn) clearBtn.addEventListener('click', function () {
      if (!user) return;
      if (!confirm('清空本人收藏？此操作只影响本机浏览器中的收藏，不影响公共内容。')) return;
      store(favKey(), []);
      render();
      toast('已清空收藏');
    });
  }

  /* ------------------------------------------------ 回访清单 */
  function initChecklist() {
    var root = $('#checklist');
    if (!root) return;
    var items = $$('input[type="checkbox"]', root);
    var fill = $('#chk-fill');
    var text = $('#chk-text');
    var render = function (save) {
      var done = 0;
      items.forEach(function (cb) {
        var row = cb.closest('.check-item');
        if (row) row.classList.toggle('is-done', cb.checked);
        if (cb.checked) done++;
      });
      var pct = items.length ? Math.round(done / items.length * 100) : 0;
      if (fill) fill.style.width = pct + '%';
      if (text) text.textContent = done + ' / ' + items.length + ' 已完成';
      if (save && user) {
        store('check:' + user.sid, items.map(function (cb) { return cb.checked ? 1 : 0; }));
        updateHubStats();
      }
    };
    var saved = user ? store('check:' + user.sid) : null;
    if (saved && saved.length === items.length) {
      items.forEach(function (cb, i) { cb.checked = !!saved[i]; });
    }
    render(false);
    items.forEach(function (cb) { cb.addEventListener('change', function () { render(true); if (cb.checked) toast('已完成一项，继续保持'); }); });
    var reset = $('#chk-reset');
    if (reset) reset.addEventListener('click', function () {
      items.forEach(function (cb) { cb.checked = false; });
      render(true);
      toast('清单已重置');
    });
  }

  /* ------------------------------------------------ 个人记录中心统计 */
  function updateHubStats() {
    if (!$('#hub-stats')) return;
    var favs = user ? getFavs().length : 0;
    var mis = user ? getMistakes() : [];
    var open = mis.filter(function (m) { return !m.done; }).length;
    var chk = user ? (store('check:' + user.sid) || []) : [];
    var chkDone = chk.filter(Boolean).length;
    $('#stat-fav').textContent = favs;
    $('#stat-mis').textContent = mis.length;
    $('#stat-open').textContent = open;
    $('#stat-chk').textContent = user ? (chkDone + ' / ' + (chk.length || 4)) : '0 / 4';
    var gate = $('#hub-gate');
    var body = $('#hub-body');
    if (gate && body) {
      gate.hidden = !!user;
      body.hidden = !user;
    }
  }

  /* ------------------------------------------------ 个人记录页登录门 */
  function initPersonalGate() {
    var gate = $('#personal-gate');
    var body = $('#personal-body');
    if (!gate && !$('#hub-stats')) return;
    var sync = function () {
      if (gate && body) { gate.hidden = !!user; body.hidden = !user; }
      if ($('#hub-stats')) updateHubStats();
    };
    sync();
    document.addEventListener('gys:authchange', sync);
  }

  /* ------------------------------------------------ 首页继续学习 */
  function initContinue() {
    var title = $('#home-continue-title');
    var desc = $('#home-continue-desc');
    var link = $('#home-continue-link');
    if (!title || !desc || !link) return;
    var dTitle = title.innerHTML;
    var dDesc = desc.textContent;
    var dHref = link.getAttribute('href');
    var dText = link.textContent;
    var render = function () {
      var pos = user ? store('pos:' + user.sid) : null;
      if (!pos || !pos.page) {
        title.innerHTML = dTitle; desc.textContent = dDesc;
        link.setAttribute('href', dHref); link.textContent = dText;
        return;
      }
      title.innerHTML = '<span class="no">' + esc(pos.page) + '</span>' + esc(pos.title || '继续上次内容');
      desc.textContent = '上次停在 ' + (pos.module || '') + ' · ' + (pos.chapter || '') + '；只记录在本机浏览器。';
      link.setAttribute('href', BASE + 'pages/' + esc(pos.page) + '.html');
      link.textContent = '继续 →';
    };
    render();
    document.addEventListener('gys:authchange', render);
    document.addEventListener('gys:poschange', render);
  }

  /* ------------------------------------------------ 通用筛选（列表页 / 检索页） */
  function facetValuesFromData(data, key) {
    var map = {};
    data.forEach(function (c) {
      var v = c[key];
      if (v == null || v === '') return;
      map[v] = (map[v] || 0) + 1;
    });
    return map;
  }

  function initListFilters() {
    var root = $('#list-root');
    if (!root) return;
    var cards = $$('.content-card', root);
    var state = { chapter: [], knowledge: [], type: [], difficulty: [], audience: [] };
    var inputs = $$('.facet-item input[data-facet]');

    var getCardVals = function (card, key) {
      var raw = card.getAttribute('data-' + key) || '';
      return raw.split('|').filter(Boolean);
    };
    var match = function (card) {
      return Object.keys(state).every(function (key) {
        var want = state[key];
        if (!want.length) return true;
        var vals = getCardVals(card, key);
        return want.some(function (w) { return vals.indexOf(w) >= 0; });
      });
    };
    var apply = function (updateUrl) {
      var visible = 0;
      cards.forEach(function (card) {
        var ok = match(card);
        card.classList.toggle('is-hidden', !ok);
        if (ok) visible++;
      });
      var count = $('#result-count b');
      if (count) count.textContent = visible;
      var empty = $('#list-empty');
      if (empty) empty.hidden = visible !== 0;
      var active = $('#active-filters');
      if (active) {
        var chips = [];
        Object.keys(state).forEach(function (key) {
          state[key].forEach(function (v) {
            chips.push('<span class="filter-chip">' + esc(v) +
              '<button type="button" data-remove-facet="' + key + '" data-value="' + esc(v) + '" aria-label="移除筛选">×</button></span>');
          });
        });
        active.innerHTML = chips.join('');
      }
      var clear = $('#filter-clear');
      if (clear) clear.style.visibility = Object.keys(state).some(function (k) { return state[k].length; }) ? 'visible' : 'hidden';
      if (updateUrl) {
        try {
          var p = new URLSearchParams();
          Object.keys(state).forEach(function (key) { state[key].forEach(function (v) { p.append(key, v); }); });
          var qs = p.toString();
          history.replaceState(null, '', location.pathname + (qs ? '?' + qs : ''));
        } catch (e) {}
      }
    };
    var syncFromInputs = function () {
      state = { chapter: [], knowledge: [], type: [], difficulty: [], audience: [] };
      inputs.forEach(function (inp) {
        if (inp.checked) state[inp.dataset.facet].push(inp.value);
      });
    };
    // 初始化：从 URL 恢复
    try {
      var params = new URLSearchParams(location.search);
      inputs.forEach(function (inp) {
        if (params.getAll(inp.dataset.facet).indexOf(inp.value) >= 0) inp.checked = true;
      });
    } catch (e) {}
    syncFromInputs();
    apply(false);
    inputs.forEach(function (inp) {
      inp.addEventListener('change', function () { syncFromInputs(); apply(true); });
    });
    var clear = $('#filter-clear');
    if (clear) clear.addEventListener('click', function () {
      inputs.forEach(function (inp) { inp.checked = false; });
      syncFromInputs(); apply(true);
    });
    var active = $('#active-filters');
    if (active) active.addEventListener('click', function (e) {
      var b = e.target.closest('[data-remove-facet]');
      if (!b) return;
      var key = b.dataset.removeFacet;
      var val = b.dataset.value;
      inputs.forEach(function (inp) {
        if (inp.dataset.facet === key && inp.value === val) inp.checked = false;
      });
      syncFromInputs(); apply(true);
    });
    // 移动端筛选抽屉
    var toggle = $('#filter-toggle');
    var drawer = $('#filter-drawer');
    if (toggle && drawer) {
      toggle.addEventListener('click', function () { drawer.classList.add('open'); });
      $$('.filter-drawer-close, #filter-done').forEach(function (b) {
        b.addEventListener('click', function () { drawer.classList.remove('open'); });
      });
    }
  }

  /* ------------------------------------------------ 检索 */
  function normalize(s) { return String(s || '').toLowerCase().replace(/\s+/g, ''); }

  function resolveQuery(raw) {
    var q = String(raw || '').trim();
    if (!q) return { q: '', effective: '' };
    var vocab = GYS.vocab || [];
    for (var i = 0; i < vocab.length; i++) {
      var v = vocab[i];
      if (v.term === q) return { q: q, effective: q, note: '' };
      for (var j = 0; j < (v.variants || []).length; j++) {
        if (v.variants[j] === q) {
          return { q: q, effective: v.term, note: '已按优选术语「' + v.term + '」检索（你输入的是「' + q + '」）' };
        }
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
      chapter: params.getAll('chapter'),
      knowledge: params.getAll('knowledge'),
      type: params.getAll('type'),
      difficulty: params.getAll('difficulty'),
      audience: params.getAll('audience')
    };
    var contents = Object.keys(GYS.contents).map(function (cid) {
      var c = GYS.contents[cid];
      var copy = {};
      for (var k in c) copy[k] = c[k];
      copy.id = cid;
      return copy;
    });

    var termNote = $('#term-note');
    if (termNote) {
      if (resolved.note) { termNote.textContent = resolved.note; termNote.hidden = false; }
      else termNote.hidden = true;
    }

    var hit = function (c, q) {
      if (!q) return true;
      var nq = normalize(q);
      var hay = [c.title, c.summary, (c.keywords || []).join(''), c.knowledge, c.type, c.chapter, c.source, c.id].join(' ').toLowerCase();
      return hay.replace(/\s+/g, '').indexOf(nq) >= 0;
    };
    var termHits = function (c, q) {
      // 变体补充：用户输入的口头说法也命中主题词
      if (!q) return true;
      var nq = normalize(q);
      var syn = (GYS.synonyms || {})[q] || [];
      if (syn.length) {
        var hay = [(c.keywords || []).join(''), c.title, c.summary].join('').toLowerCase();
        return syn.some(function (s) { return hay.indexOf(normalize(s)) >= 0; });
      }
      return false;
    };

    var baseSet = function () {
      return contents.filter(function (c) { return hit(c, state.q) || termHits(c, state.q); });
    };

    var buildFacet = function (data, key, label, container) {
      var values = facetValuesFromData(data, key);
      var order = GYS.facetOrder && GYS.facetOrder[key];
      var keys = Object.keys(values);
      if (order) keys.sort(function (a, b) { return order.indexOf(a) - order.indexOf(b); });
      else keys.sort();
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
      var nq = esc(q);
      try {
        return t.replace(new RegExp('(' + nq.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + ')', 'gi'), '<mark>$1</mark>');
      } catch (e) { return t; }
    };

    var render = function (updateUrl) {
      var data = baseSet();
      // 分面内 OR、分面间 AND
      var filtered = data.filter(function (c) {
        return ['chapter', 'knowledge', 'type', 'difficulty', 'audience'].every(function (key) {
          if (!state[key].length) return true;
          return state[key].indexOf(c[key]) >= 0;
        });
      });
      filtered.sort(function (a, b) {
        var at = a.title === state.q ? 0 : 1;
        var bt = b.title === state.q ? 0 : 1;
        if (at !== bt) return at - bt;
        return a.id.localeCompare(b.id);
      });
      var countEl = $('#search-summary');
      if (countEl) {
        countEl.innerHTML = '共 <b>' + filtered.length + '</b> 条结果' +
          (state.q ? ' · 关键词「<b>' + esc(state.q) + '</b>」' : ' · 全部内容');
      }
      if (!filtered.length) {
        root.innerHTML = '<div class="empty-state">' +
          '<div class="es-icon">∅</div><h3>没有找到匹配的内容</h3>' +
          '<p>检索框支持输入自然用词并匹配标记表中的优选术语。可以换一个说法，或清除筛选后重试。</p>' +
          '<button class="btn btn-outline btn-sm" id="search-reset">清除筛选</button></div>';
        var reset = $('#search-reset');
        if (reset) reset.addEventListener('click', function () {
          state.chapter = []; state.knowledge = []; state.type = []; state.difficulty = []; state.audience = [];
          input.value = ''; state.q = '';
          render(true); refreshFacets();
        });
      } else {
        root.innerHTML = filtered.map(function (c) {
          var url = BASE + 'pages/' + ((GYS.pageOf || {})[c.id] || '') + '.html';
          return '<a class="content-card result-card" href="' + esc(url) + '">' +
            '<div class="cc-head"><span class="cc-id">' + esc(c.id) + '</span>' +
            '<h3 class="cc-title">' + highlight(c.title, state.q) + '</h3>' +
            '<span class="cc-type"><span class="tag">' + esc(c.type) + '</span></span></div>' +
            '<p class="cc-abstract">' + highlight(c.summary, state.q) + '</p>' +
            '<div class="cc-meta"><span class="src">来源：' + esc(c.source) + '</span><span class="sep">·</span>' +
            '<span>学期：' + esc(c.term) + '</span><span class="sep">·</span><span>难度：' + esc(c.difficulty) + '</span></div>' +
            '<span class="cc-view">查看 <span class="arr">→</span></span></a>';
        }).join('');
      }
      // 分面：对当前关键词结果计数
      var facetBox = $('#search-facets');
      if (facetBox) {
        buildFacet(data, 'chapter', '章节', $('#sf-chapter'));
        buildFacet(data, 'knowledge', '知识点', $('#sf-knowledge'));
        buildFacet(data, 'type', '内容类型', $('#sf-type'));
        buildFacet(data, 'difficulty', '难度', $('#sf-difficulty'));
        buildFacet(data, 'audience', '适用对象', $('#sf-audience'));
      }
      if (updateUrl) {
        try {
          var p = new URLSearchParams();
          if (state.q) p.set('q', state.q);
          ['chapter', 'knowledge', 'type', 'difficulty', 'audience'].forEach(function (k) {
            state[k].forEach(function (v) { p.append(k, v); });
          });
          history.replaceState(null, '', location.pathname + (p.toString() ? '?' + p.toString() : ''));
        } catch (e) {}
      }
    };

    var refreshFacets = function () { render(false); };

    var onFacetChange = function (e) {
      var t = e.target;
      if (!t || !t.dataset.searchFacet) return;
      var key = t.dataset.searchFacet;
      var val = t.value;
      if (t.checked) { if (state[key].indexOf(val) < 0) state[key].push(val); }
      else state[key] = state[key].filter(function (v) { return v !== val; });
      render(true);
    };
    document.addEventListener('change', onFacetChange);
    var sidebar = $('#search-facets');
    if (sidebar) sidebar.addEventListener('click', function (e) {
      var b = e.target.closest('#search-clear');
      if (!b) return;
      state = { q: state.q, chapter: [], knowledge: [], type: [], difficulty: [], audience: [] };
      render(true);
    });
    var toggle = $('#filter-toggle');
    var drawer = $('#filter-drawer');
    if (toggle && drawer) {
      toggle.addEventListener('click', function () { drawer.classList.add('open'); });
      $$('.filter-drawer-close, #filter-done').forEach(function (b) {
        b.addEventListener('click', function () { drawer.classList.remove('open'); });
      });
    }
    var form = $('#search-form');
    if (form) form.addEventListener('submit', function (e) {
      e.preventDefault();
      var q = input.value.trim();
      var r = resolveQuery(q);
      state.q = r.effective;
      if (termNote) {
        if (r.note) { termNote.textContent = r.note; termNote.hidden = false; }
        else termNote.hidden = true;
      }
      render(true);
    });
    render(false);
  }

  /* ------------------------------------------------ 解答展开 */
  function initSolution() {
    $$('.js-toggle-solution').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var panel = document.getElementById(btn.getAttribute('aria-controls'));
        if (!panel) return;
        var open = panel.hidden;
        panel.hidden = !open;
        btn.setAttribute('aria-expanded', open ? 'true' : 'false');
        btn.querySelector('.btn-label').textContent = open ? '收起解析' : '展开解析';
        btn.querySelector('.chev').style.transform = open ? 'rotate(90deg)' : 'rotate(0deg)';
        if (open) panel.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      });
    });
  }

  /* ------------------------------------------------ 音频播放器 */
  function initAudio() {
    $$('.audio-player').forEach(function (player) {
      var audio = new Audio(player.dataset.src);
      audio.preload = 'metadata';
      var playBtn = $('.ap-play', player);
      var timeEl = $('.ap-time', player);
      var wave = $('.waveform', player);
      var bars = [];
      var N = 56;
      for (var i = 0; i < N; i++) {
        var b = document.createElement('span');
        b.className = 'bar';
        var h = 10 + Math.abs(Math.sin(i * 1.7) * 28 + Math.sin(i * 0.53 + 1.2) * 14);
        b.style.height = Math.min(58, h) + 'px';
        wave.appendChild(b);
        bars.push(b);
      }
      var fmt = function (t) {
        if (!isFinite(t) || t < 0) t = 0;
        var m = Math.floor(t / 60);
        var s = Math.floor(t % 60);
        return m + ':' + (s < 10 ? '0' : '') + s;
      };
      var render = function () {
        var d = audio.duration || 0;
        timeEl.textContent = fmt(audio.currentTime) + ' / ' + fmt(d);
        var p = d ? audio.currentTime / d : 0;
        bars.forEach(function (b, i) { b.classList.toggle('played', i / N < p); });
      };
      playBtn.addEventListener('click', function () {
        if (audio.paused) { audio.play(); } else { audio.pause(); }
      });
      audio.addEventListener('play', function () {
        playBtn.innerHTML = '<svg viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="5" width="4" height="14" rx="1"/><rect x="14" y="5" width="4" height="14" rx="1"/></svg>';
      });
      audio.addEventListener('pause', function () {
        playBtn.innerHTML = '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M8 5.5v13l11-6.5z"/></svg>';
      });
      audio.addEventListener('timeupdate', render);
      audio.addEventListener('loadedmetadata', render);
      audio.addEventListener('ended', function () { audio.currentTime = 0; render(); });
      wave.addEventListener('click', function (e) {
        var rect = wave.getBoundingClientRect();
        var p = Math.min(1, Math.max(0, (e.clientX - rect.left) / rect.width));
        if (audio.duration) audio.currentTime = p * audio.duration;
      });
      render();
    });
  }

  /* ------------------------------------------------ 图片放大 */
  function initLightbox() {
    var dlg = $('#lightbox');
    if (!dlg) return;
    var img = $('img', dlg);
    var cap = $('.lb-cap', dlg);
    $$('img.zoomable').forEach(function (el) {
      el.addEventListener('click', function () {
        img.src = el.src;
        cap.textContent = el.alt || '';
        if (typeof dlg.showModal === 'function') dlg.showModal();
      });
    });
    dlg.addEventListener('click', function (e) { if (e.target === dlg || e.target === img) dlg.close(); });
  }

  /* ------------------------------------------------ 长文目录 */
  function initToc() {
    var toc = $('#toc');
    var prose = $('.prose');
    if (!toc || !prose) return;
    var heads = $$('.prose h2, .prose h3').filter(function (h) { return h.textContent.trim(); });
    if (heads.length < 5) { toc.parentElement.style.display = 'none'; return; }
    var items = heads.map(function (h, i) {
      if (h.id) return h;
      h.id = 'sec-' + i;
      return h;
    });
    toc.innerHTML = '<h4>本页目录</h4><ol>' + items.map(function (h) {
      var lv = h.tagName === 'H3' ? ' class="lv3"' : '';
      return '<li><a href="#' + h.id + '"' + lv + '>' + esc(h.textContent.trim()) + '</a></li>';
    }).join('') + '</ol>';
    var links = $$('a', toc);
    var map = {};
    links.forEach(function (a) { map[a.getAttribute('href').slice(1)] = a; });
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting) {
          links.forEach(function (a) { a.classList.remove('on'); });
          var a = map[en.target.id];
          if (a) a.classList.add('on');
        }
      });
    }, { rootMargin: '-20% 0px -70% 0px', threshold: 0 });
    items.forEach(function (h) { io.observe(h); });
  }

  /* ------------------------------------------------ 全局小件 */
  function initGlobals() {
    var top = $('#back-top');
    if (top) {
      top.addEventListener('click', function () { window.scrollTo({ top: 0, behavior: 'smooth' }); });
      window.addEventListener('scroll', function () {
        top.classList.toggle('show', window.scrollY > 600);
      }, { passive: true });
    }
    var y = document.querySelector('[data-year]');
    if (y) y.textContent = new Date().getFullYear();
  }

  /* ------------------------------------------------ 登录页 */
  function initLogin() {
    var form = $('#login-form');
    if (!form) return;
    var sid = $('#login-sid');
    var pwd = $('#login-pwd');
    var err = $('#login-error');
    var params = new URLSearchParams(location.search);
    var next = params.get('next') || 'index.html';
    if (!/^[a-z0-9._/-]+$/i.test(next) || next.indexOf('..') >= 0) next = 'index.html';
    if (user) {
      var badge = $('#login-state');
      if (badge) {
        badge.textContent = '当前已登录：' + user.sid + '，可直接继续。';
        badge.hidden = false;
      }
      var outBtn = $('#login-logout');
      if (outBtn) outBtn.hidden = false;
    }
    var doLogin = function (sidVal) {
      if (!/^\d{10}$/.test(sidVal)) {
        err.textContent = '请填写 10 位学号，例如 2500016649。';
        err.classList.add('show');
        sid.focus();
        return;
      }
      if (!pwd.value.trim() && !form.dataset.demo) {
        err.textContent = '请填写密码。';
        err.classList.add('show');
        pwd.focus();
        return;
      }
      saveUser({ sid: sidVal, at: Date.now() });
      toast('登录成功，正在进入…');
      setTimeout(function () { location.href = next; }, 420);
    };
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      err.classList.remove('show');
      doLogin(sid.value.trim());
    });
    var demo = $('#demo-login');
    if (demo) demo.addEventListener('click', function () {
      sid.value = '2500016649';
      pwd.value = 'demo';
      form.dataset.demo = '1';
      err.classList.remove('show');
      doLogin('2500016649');
    });
    var out = $('#login-logout');
    if (out) out.addEventListener('click', function () { logout(); location.reload(); });
  }

  /* ------------------------------------------------ 工具：为正文 C 编号建立链接 */
  function linkifyCids() {
    var prose = $('.prose');
    if (!prose) return;
    // 正文中的 C09 等编号在服务端已转为链接（避免误伤代码与公式），此处仅处理遗漏
  }

  document.addEventListener('DOMContentLoaded', function () {
    initHeader();
    initLearningPosition();
    initFavorites();
    initMistakeDialog();
    initFavoritesPage();
    initChecklist();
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
    initLogin();
    linkifyCids();
  });

  // 供页面内联调用
  window.GYSUI = { toast: toast, contentUrl: contentUrl };
})();
