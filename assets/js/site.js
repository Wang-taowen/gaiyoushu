/* 概有数 · 全站交互
   检索与导航由浏览器完成。个人记录按运行方式保存在服务器或离线演示浏览器。 */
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

  /* ------------------------------------------------ 本机身份（无账号） */
  var legacy = store('user');
  var user = { sid: legacy && legacy.sid ? legacy.sid : 'local', name: '本机记录' };

  function renderUser() {
    var slot = $('#user-slot');
    if (!slot) return;
    slot.innerHTML =
      '<span class="user-chip" title="个人记录仅保存在本机浏览器，不上传服务器">' +
      '<span class="dot"></span><span class="sid">本机记录</span></span>';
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
  var learningAnchor = /^(slide|question)-(\d+)$/;

  function getPosition() { return store('pos:' + user.sid); }
  function getChecklist() { return store('check:' + user.sid) || []; }

  function learningLocation(pos) {
    var match = learningAnchor.exec(pos.anchor || '');
    if (!match) return '';
    return match[1] === 'slide' ? '课件第 ' + match[2] + ' 页' : '第 ' + match[2] + ' 题';
  }

  function learningHref(pos) {
    if (!/^[a-z0-9]+(?:\.[a-z0-9]+)*$/.test(pos.page || '')) return BASE + 'index.html';
    return BASE + 'pages/' + pos.page + '.html' + (learningAnchor.test(pos.anchor || '') ? '#' + pos.anchor : '');
  }

  function initLearningPosition() {
    var holder = $('#page-data');
    if (!holder || !['资源学习', '练习核对'].includes(holder.dataset.module)) return;
    var sid = user.sid;
    var rec = {
      page: holder.dataset.page,
      title: holder.dataset.title,
      module: holder.dataset.module,
      chapter: holder.dataset.chapter
    };
    var anchors = $$('.slide-sep[id], .exam-question[id]');
    var header = $('.site-header');
    var timer;

    function save(anchor) {
      var prev = getPosition();
      if (prev && prev.page === rec.page && (prev.anchor || '') === anchor) return;
      store('pos:' + sid, Object.assign({ anchor: anchor, at: Date.now() }, rec));
    }

    function saveVisible() {
      var headerEdge = (header ? header.getBoundingClientRect().bottom : 0) + 36;
      var padding = parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop) || 0;
      var margin = anchors.length ? parseFloat(getComputedStyle(anchors[0]).scrollMarginTop) || 0 : 0;
      var edge = Math.max(headerEdge, padding + margin + 2);
      var current = '';
      for (var i = 0; i < anchors.length; i++) {
        if (anchors[i].getBoundingClientRect().top > edge) break;
        current = anchors[i].id;
      }
      save(current);
    }

    function saveLinkedPosition() {
      var hash = location.hash.slice(1);
      if (anchors.some(function (item) { return item.id === hash; })) save(hash);
      else saveVisible();
    }

    saveLinkedPosition();
    if (!anchors.length) return;
    window.addEventListener('scroll', function () {
      clearTimeout(timer);
      timer = setTimeout(saveVisible, 180);
    }, { passive: true });
    window.addEventListener('hashchange', saveLinkedPosition);
    window.addEventListener('pagehide', function () {
      clearTimeout(timer);
      saveVisible();
    });
    window.addEventListener('pageshow', function (event) {
      if (event.persisted) saveVisible();
    });
  }

  /* ------------------------------------------------ 收藏 */
  function favKey() { return 'fav:' + user.sid; }
  function getFavs() { return store(favKey()) || []; }
  function isFav(cid) { return getFavs().indexOf(cid) >= 0; }
  function paintFavorites() {
    $$('[data-fav]').forEach(function (button) {
      var selected = isFav(button.dataset.fav);
      button.classList.toggle('on', selected);
      var label = button.querySelector('.fav-label');
      if (label) label.textContent = selected ? '已收藏' : '收藏';
    });
    document.dispatchEvent(new CustomEvent('gys:favchange'));
    updateHubStats();
  }

  function toggleFav(cid) {
    var key = favKey();
    var list = getFavs();
    var i = list.indexOf(cid);
    if (i >= 0) list.splice(i, 1); else list.unshift(cid);
    store(key, list);
    paintFavorites();
    toast(list.indexOf(cid) >= 0 ? '已加入收藏' : '已取消收藏');
    return true;
  }
  function initFavorites() {
    $$('[data-fav]').forEach(function (btn) {
      var cid = btn.dataset.fav;
      btn.classList.toggle('on', isFav(cid));
      var label = btn.querySelector('.fav-label');
      if (label) label.textContent = isFav(cid) ? '已收藏' : '收藏';
      btn.addEventListener('click', function () { toggleFav(cid); });
    });
  }

  /* ------------------------------------------------ 错因 */
  function mistakeKey() { return 'mistakes:' + user.sid; }
  function getMistakes() { return store(mistakeKey()) || []; }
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
        '<h3>还没有错因记录</h3><p>在例题、练习或试题页点击「记录错因」，只需写下错的步骤并选出对应讲解。</p></div>';
      return;
    }
    root.innerHTML = list.map(function (m) {
      return '<div class="mistake-item" data-id="' + esc(m.id) + '">' +
        '<div class="mi-head"><span class="mi-ch">' + esc(m.chapter || '') + '</span>' +
        '<span class="mi-tag ' + (m.done ? 'done' : '') + '">' + (m.done ? '已重做' : '待重做') + '</span>' +
        '<span class="mi-ch">' + esc(fmtDate(m.at || m.created_at)) + '</span>' +
        '<span class="mi-actions">' +
        '<button class="mini-btn" data-mi-toggle="' + esc(m.id) + '">' + (m.done ? '标记未重做' : '标记已重做') + '</button>' +
        '<button class="mini-btn" data-mi-del="' + esc(m.id) + '">删除</button></span></div>' +
        '<div class="mi-step">' + esc(m.step) + '</div>' +
        '<div class="mi-meta"><span>类型：' + esc(m.kind || '未注明') + '</span>' +
        (m.cid ? '<span>对应讲解：<a class="cid-link" href="' + esc(contentUrl(m.cid)) + '">' + esc(contentTitle(m.cid)) + '</a></span>' : '') +
        '</div></div>';
    }).join('');
  }
  function initMistakeDialog() {
    var dlg = $('#mistake-dialog');
    if (!dlg) return;
    var form = $('#mistake-form');
    $$('[data-mistake-open]').forEach(function (btn) {
      btn.addEventListener('click', function () {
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
    if (form) form.addEventListener('submit', async function (e) {
      e.preventDefault();
      var step = $('#mf-step').value.trim();
      if (!step) { toast('请写下错的步骤'); $('#mf-step').focus(); return; }
      var saved = await saveMistake({
        chapter: $('#mf-chapter').value,
        step: step,
        cid: $('#mf-cid') ? $('#mf-cid').value : '',
        kind: ($('input[name="mf-kind"]:checked') || {}).value || ''
      });
      if (!saved) return;
      dlg.close();
      toast('已保存错因，仅存本机浏览器');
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
  function contentTitle(cid) { return (GYS.contents[cid] || {}).title || '未找到对应内容'; }

  function initFavoritesPage() {
    var root = $('#fav-list');
    if (!root) return;
    var render = function () {
      var list = getFavs();
      if (!list.length) {
        root.innerHTML = '<div class="empty-state" style="padding:36px 20px">' +
          '<h3>还没有收藏</h3><p>在任意内容页点击「收藏」即可在这里找回。</p>' +
          '<a class="btn btn-outline btn-sm" href="' + BASE + 'search.html">去检索内容</a></div>';
        return;
      }
      root.innerHTML = '<div class="fav-grid">' + list.map(function (cid) {
        var c = GYS.contents[cid] || {};
        return '<div class="fav-card">' +
          '<button class="fc-del" data-fav-del="' + esc(cid) + '" title="取消收藏">×</button>' +
          '<div class="fc-id">' + esc(c.type || '收藏内容') + '</div>' +
          '<div class="fc-title"><a href="' + esc(contentUrl(cid)) + '">' + esc(contentTitle(cid)) + '</a></div>' +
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
        var p = getPosition();
        if (!p) { posRoot.innerHTML = '<p class="related-empty">还没有记录。浏览资源或练习后会自动记录。</p>'; return; }
        var locationLabel = learningLocation(p);
        posRoot.innerHTML = '<div class="position-card"><div class="pc-body">' +
          '<div class="pc-k">上次停在 · ' + esc(p.module) + ' · ' + esc(p.chapter) +
          (locationLabel ? ' · ' + esc(locationLabel) : '') + '</div>' +
          '<div class="pc-title">' + esc(p.title) + '</div></div>' +
          '<a class="btn btn-primary btn-sm" href="' + esc(learningHref(p)) + '">继续学习 →</a></div>';
      };
      renderPos();
      document.addEventListener('gys:poschange', renderPos);
      window.addEventListener('pageshow', function (event) {
        if (event.persisted) renderPos();
      });
    }
    var clearBtn = $('#fav-clear');
    if (clearBtn) clearBtn.addEventListener('click', function () {
      if (!confirm('清空本机收藏？')) return;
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
      if (save) {
        var entries = items.map(function (cb) { return cb.checked ? 1 : 0; });
        store('check:' + user.sid, entries);
        updateHubStats();
      }
    };
    var saved = getChecklist();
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
    var favs = getFavs().length;
    var mis = getMistakes();
    var open = mis.filter(function (m) { return !m.done; }).length;
    var chk = getChecklist();
    var chkDone = chk.filter(Boolean).length;
    $('#stat-fav').textContent = favs;
    $('#stat-mis').textContent = mis.length;
    $('#stat-open').textContent = open;
    $('#stat-chk').textContent = chkDone + ' / ' + (chk.length || 4);
  }

  /* ------------------------------------------------ 首页继续学习 */
  function initContinue() {
    var title = $('#home-continue-title');
    var desc = $('#home-continue-desc');
    var link = $('#home-continue-link');
    var resume = title && title.closest('.home-resume');
    if (!resume || !desc || !link) return;
    var render = function () {
      var pos = getPosition();
      resume.hidden = !pos || !pos.page;
      if (resume.hidden) return;
      title.textContent = pos.title || '继续上次内容';
      var locationLabel = learningLocation(pos);
      desc.textContent = '上次停在 ' + [pos.module, pos.chapter, locationLabel].filter(Boolean).join(' · ') + '。';
      link.setAttribute('href', learningHref(pos));
      link.textContent = '继续 →';
    };
    render();
    document.addEventListener('gys:poschange', render);
    window.addEventListener('pageshow', function (event) {
      if (event.persisted) render();
    });
  }

  /* ------------------------------------------------ 通用筛选（列表页 / 检索页） */
  function facetValues(value) {
    if (Array.isArray(value)) return value;
    return value == null || value === '' ? [] : [value];
  }

  function facetValuesFromData(data, key) {
    var map = {};
    data.forEach(function (c) {
      facetValues(c[key]).forEach(function (v) { map[v] = (map[v] || 0) + 1; });
    });
    return map;
  }

  function resultQuery(state, query) {
    var params = new URLSearchParams();
    if (query) params.set('q', query);
    Object.keys(state).forEach(function (key) {
      state[key].forEach(function (value) { params.append(key, value); });
    });
    var text = params.toString();
    return text ? '?' + text : '';
  }

  function withReturn(href, from) {
    return href + '?' + new URLSearchParams({ from: from }).toString();
  }

  function renderFilterChips(container, state) {
    if (!container) return;
    var chips = [];
    Object.keys(state).forEach(function (key) {
      state[key].forEach(function (value) {
        chips.push('<span class="filter-chip">' + esc(value) +
          '<button type="button" data-remove-facet="' + key + '" data-value="' + esc(value) +
          '" aria-label="移除筛选条件 ' + esc(value) + '">×</button></span>');
      });
    });
    container.innerHTML = chips.join('');
    container.hidden = !chips.length;
  }

  function initResultReturn() {
    var button = $('.back-btn');
    if (!button) return;
    var from = new URLSearchParams(location.search).get('from') || '';
    if (!/^(?:search\.html|pages\/[a-z0-9]+(?:\.[a-z0-9]+)*\.html)(?:\?[^#\r\n]*)?$/.test(from)) return;
    button.href = BASE + from;
    button.textContent = from.startsWith('search.html') ? '← 返回检索结果' : '← 返回筛选结果';
    var fragment = location.hash.slice(1);
    if (!/^(?:slide|c80|question)-\d+$/.test(fragment)) return;
    var target = document.getElementById(fragment);
    if (!target) return;
    var returnLink = document.createElement('a');
    returnLink.href = button.href;
    returnLink.textContent = button.textContent;
    returnLink.className = fragment.startsWith('slide-') ? 'slide-return' : 'section-return';
    if (fragment.startsWith('slide-')) target.appendChild(returnLink);
    else target.insertAdjacentElement(fragment.startsWith('question-') ? 'afterbegin' : 'afterend', returnLink);
  }

  function initListFilters() {
    var root = $('#list-root');
    if (!root) return;
    var cards = $$('.content-card', root);
    var links = cards.map(function (card) { return card.getAttribute('href'); });
    var inputs = $$('.facet-item input[data-facet]');
    var state = {};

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
      var qs = resultQuery(state);
      var from = root.dataset.listPath + qs;
      cards.forEach(function (card, i) {
        var ok = match(card);
        card.classList.toggle('is-hidden', !ok);
        card.setAttribute('href', qs ? withReturn(links[i], from) : links[i]);
        if (ok) visible++;
      });
      var count = $('#result-count b');
      if (count) count.textContent = visible;
      var empty = $('#list-empty');
      if (empty) empty.hidden = visible !== 0;
      renderFilterChips($('#active-filters'), state);
      var clear = $('#filter-clear');
      if (clear) clear.style.visibility = qs ? 'visible' : 'hidden';
      if (updateUrl) {
        try {
          history.replaceState(null, '', location.pathname + qs);
        } catch (e) {}
      }
    };
    var syncFromInputs = function () {
      state = {};
      inputs.forEach(function (inp) {
        if (inp.checked) {
          var key = inp.dataset.facet;
          if (!state[key]) state[key] = [];
          state[key].push(inp.value);
        }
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
  function normalizeSearch(value) {
    return String(value || '').normalize('NFKC').toLowerCase().replace(/\s+/g, '')
      .replace(/\b(?:19|20)?(\d{2})年?([春秋])季?/g, '$1$2');
  }

  function initSearch() {
    var root = $('#search-results');
    if (!root) return;
    var input = $('#search-input');
    var params = new URLSearchParams(location.search);
    var initial = params.get('q') || '';
    input.value = initial;
    var facets = [
      ['chapter', '章节'], ['knowledge', '知识点'], ['type', '内容类型'],
      ['answer', '解答情况'], ['difficulty', '难度'], ['audience', '适用对象']
    ];
    var state = {};
    facets.forEach(function (facet) { state[facet[0]] = params.getAll(facet[0]); });
    var contents = Object.keys(GYS.contents).map(function (cid) {
      var c = GYS.contents[cid];
      var topics = facetValues(c.knowledge).map(normalizeSearch);
      var sections = (c.sections || []).map(function (section) {
        return { title: section[0], anchor: section[1], normalized: normalizeSearch(section[0]) };
      });
      var fields = [c.title, c.summary, c.type, c.chapter, c.source, c.term, c.answer, cid]
        .concat(c.keywords || []).map(normalizeSearch).concat(topics);
      sections.forEach(function (section) { fields.push(section.normalized); });
      return Object.assign({ id: cid, searchFields: fields, searchTopics: topics, searchSections: sections, searchBody: normalizeSearch((GYS.bodies || {})[cid]) }, c);
    });
    var examTerms = { term: '试题', variants: ['往年题', '往年试题', '往年卷', '历年试题', '真题'] };
    var textbookTerms = { term: '教材', variants: ['课本', '教材解析文本'] };
    var vocab = (GYS.vocab || []).concat(examTerms, textbookTerms);
    var terms = new Map();
    vocab.forEach(function (entry) { terms.set(normalizeSearch(entry.term), entry); });
    vocab.forEach(function (entry) {
      (entry.variants || []).forEach(function (variant) {
        var key = normalizeSearch(variant);
        if (!terms.has(key)) terms.set(key, entry);
      });
    });
    var knownWords = new Set(terms.keys());
    var exactFields = new Map();
    contents.forEach(function (c) {
      ['chapter', 'type', 'answer'].forEach(function (field) {
        if (!c[field]) return;
        var word = normalizeSearch(c[field]);
        exactFields.set(word, field);
        knownWords.add(word);
      });
      facetValues(c.knowledge).forEach(function (topic) { knownWords.add(normalizeSearch(topic)); });
    });
    var prefixes = Array.from(knownWords).filter(function (word) { return word.length >= 2; })
      .sort(function (a, b) { return b.length - a.length; });
    var questionVocabulary = Array.from(new Set(contents.flatMap(function (c) {
      return Object.values(c.questions || {}).flat().map(normalizeSearch);
    })));

    function queryParts(text) {
      return text.split(/[\s,，、+＋]+/).map(normalizeSearch).filter(Boolean);
    }

    function canonical(word) {
      if (exactFields.has(word)) return word;
      var entry = terms.get(word);
      return entry ? normalizeSearch(entry.term) : word;
    }

    function resolveQuery(raw) {
      var text = raw.replace(/^(?:我想(?:找|查|看)|怎么找|请问)\s*/, '');
      var normalized = normalizeSearch(text);
      var entry = exactFields.has(normalized) ? null : terms.get(normalized);
      var effective = entry ? entry.term : text;
      var parts = queryParts(effective);
      var splitParts = [];
      parts.forEach(function (part) {
        var prefix = !knownWords.has(part) && prefixes.find(function (word) {
          return part.startsWith(word) && part.length - word.length >= 2;
        });
        if (prefix) splitParts.push(prefix, part.slice(prefix.length));
        else splitParts.push(part);
      });
      var fieldTerms = splitParts.length > 1 ? splitParts.map(canonical).filter(function (word) {
        return exactFields.has(word);
      }) : [];
      var category = canonical(normalized);
      if (exactFields.get(category) === 'type') fieldTerms = [category];
      return { raw: raw, effective: effective, phrase: normalizeSearch(effective), parts: parts,
               splitParts: splitParts, fieldTerms: fieldTerms, examsOnly: entry === examTerms };
    }

    var query = resolveQuery(initial.trim());
    var termNote = $('#term-note');

    function fieldContains(field, word) {
      if (exactFields.has(word)) return field.includes(word);
      var entry = terms.get(word);
      if (!entry) return field.includes(word);
      (entry.distinct_from || []).forEach(function (other) {
        field = field.split(normalizeSearch(other)).join(' ');
      });
      return [entry.term].concat(entry.variants || []).some(function (term) {
        return field.includes(normalizeSearch(term));
      });
    }

    function matchesQuery(c, allowBody) {
      if (!query.phrase) return true;
      if (query.examsOnly) return c.type === examTerms.term;
      if (!query.fieldTerms.every(function (word) {
        return normalizeSearch(c[exactFields.get(word)]) === word;
      })) return false;
      if (query.fieldTerms.includes(canonical(query.phrase))) return true;
      function match(word) {
        return c.searchFields.some(function (field) { return fieldContains(field, word); }) ||
          (allowBody && fieldContains(c.searchBody, word));
      }
      return match(query.phrase) ||
        (query.parts.length > 1 && query.parts.every(match)) ||
        (query.splitParts.length > query.parts.length && query.splitParts.every(match));
    }

    function matchesFilters(c, exceptKey) {
      // 同一组可选多项；不同组同时满足。
      return facets.every(function (facet) {
        var key = facet[0];
        return key === exceptKey || !state[key].length || facetValues(c[key]).some(function (value) {
          return state[key].includes(value);
        });
      });
    }

    function topicWords() {
      var topical = query.splitParts.filter(function (word) {
        return !query.fieldTerms.includes(canonical(word)) && word.length > 1;
      }).map(canonical);
      return query.phrase ? Array.from(new Set([query.phrase].concat(topical))) : [];
    }

    function requestedQuestionTopics() {
      return Array.from(new Set(query.splitParts.map(canonical))).filter(function (word) {
        return word.length > 1 && !query.fieldTerms.includes(word) &&
          questionVocabulary.some(function (label) { return fieldContains(label, word); });
      });
    }

    function questionMatches(c, requested) {
      var selected = state.knowledge.map(canonical);
      var questions = Object.entries(c.questions || {}).map(function (item) {
        return { number: item[0], labels: item[1], normalizedLabels: item[1].map(normalizeSearch) };
      });
      function hasTopic(question, word) {
        return question.normalizedLabels.some(function (label) { return fieldContains(label, word); });
      }

      var direct = requested.length || selected.length ? questions.filter(function (question) {
        return requested.every(function (word) { return hasTopic(question, word); }) &&
          (!selected.length || selected.some(function (word) { return hasTopic(question, word); }));
      }) : [];
      var groups = [];
      if (!direct.length && requested.length > 1) {
        var separate = requested.map(function (word) {
          var entry = terms.get(word);
          return {
            label: entry ? entry.term : word,
            questions: questions.filter(function (question) { return hasTopic(question, word); })
          };
        });
        if (separate.every(function (group) { return group.questions.length; })) groups = separate;
      }
      return { direct: direct, groups: groups };
    }

    function sectionMatch(c, words) {
      return c.searchSections.find(function (section) { return words.includes(section.normalized); }) ||
        c.searchSections.find(function (section) {
          return words.some(function (word) { return fieldContains(section.normalized, word); });
        });
    }

    function resultRank(c, words, section) {
      var title = normalizeSearch(c.title);
      if (title === query.phrase) return 0;
      if (query.phrase && fieldContains(title, query.phrase)) return 1;
      if (words.some(function (word) { return c.searchTopics.includes(word); })) return 2;
      if (section) return 3;
      return 4;
    }

    var buildFacet = function (data, key, label, container) {
      var values = facetValuesFromData(data, key);
      var order = GYS.facetOrder && GYS.facetOrder[key];
      var keys = Array.from(new Set(Object.keys(values).concat(state[key])));
      if (order) keys.sort(function (a, b) { return order.indexOf(a) - order.indexOf(b); });
      else keys.sort();
      container.parentElement.hidden = !keys.length;
      var list = '<div class="facet-list">' +
        keys.map(function (v) {
          var checked = state[key].indexOf(v) >= 0 ? ' checked' : '';
          var count = Object.prototype.hasOwnProperty.call(values, v) ? values[v] : 0;
          return '<label class="facet-item"><input type="checkbox" data-search-facet="' + key + '" value="' + esc(v) + '"' + checked + '>' +
            '<span class="facet-box"></span><span>' + esc(v) + '</span><span class="cnt">' + count + '</span></label>';
        }).join('') + '</div>';
      if (keys.length > 12) {
        var previous = $('details', container);
        var open = previous ? previous.open : state[key].length > 0;
        container.innerHTML = '<details class="facet-details"' + (open ? ' open' : '') +
          '><summary class="facet-title">' + label + '<span class="facet-option-count">' +
          keys.length + ' 项</span></summary>' + list + '</details>';
      } else {
        container.innerHTML = '<div class="facet-title">' + label + '</div>' + list;
      }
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
      var metadataHits = new Set(contents.filter(function (c) { return matchesQuery(c, false); }).map(function (c) { return c.id; }));
      var data = contents.filter(function (c) { return metadataHits.has(c.id) || matchesQuery(c, true); });
      var hasFilters = facets.some(function (facet) { return state[facet[0]].length > 0; });
      var qs = resultQuery(state, query.raw);
      var words = topicWords();
      var questionTopics = requestedQuestionTopics();
      var filtered = data.filter(function (c) { return matchesFilters(c); }).map(function (c) {
        var section = sectionMatch(c, words);
        var textOnly = !metadataHits.has(c.id);
        return { content: c, section: section, questions: questionMatches(c, questionTopics),
          textOnly: textOnly, rank: textOnly ? 5 : resultRank(c, words, section) };
      });
      filtered.sort(function (a, b) {
        return a.rank - b.rank || a.content.id.localeCompare(b.content.id);
      });
      var countEl = $('#search-summary');
      if (countEl) {
        countEl.innerHTML = '共 <b>' + filtered.length + '</b> 条结果' +
          (query.effective ? ' · 关键词「<b>' + esc(query.effective) + '</b>」' : ' · 全部内容');
      }
      renderFilterChips($('#search-active-filters'), state);
      if (termNote) {
        var changed = normalizeSearch(query.raw) !== query.phrase && !!query.effective;
        termNote.hidden = !changed;
        termNote.textContent = changed ? '已按「' + query.effective + '」检索（你输入的是「' + query.raw + '」）' : '';
      }
      if (!filtered.length) {
        var help = '<p>试试更短的关键词，或从上方的题目线索中选择。</p>';
        if (hasFilters) {
          help = '<p>可以清除筛选，继续查找当前关键词。</p>' +
            '<button class="btn btn-outline btn-sm" id="search-reset">清除筛选</button>';
        } else if (query.fieldTerms.includes('教材')) {
          help = '<p>站内教材解析文本收录全十章内容。</p>' +
            '<a class="btn btn-outline btn-sm" href="' + BASE + 'pages/resources.html">查看各章课件</a>';
        }
        root.innerHTML = '<div class="empty-state">' +
          '<div class="es-icon">∅</div><h3>没有找到匹配的内容</h3>' + help + '</div>';
        var reset = $('#search-reset');
        if (reset) reset.addEventListener('click', clearFilters);
      } else {
        root.innerHTML = filtered.map(function (result) {
          var c = result.content;
          var section = result.section;
          var url = withReturn(contentUrl(c.id), 'search.html' + qs);
          var summary = c.answer ? '主要考点：' + facetValues(c.knowledge).join('、') : c.summary;
          var direct = result.questions.direct;
          var groups = result.questions.groups;
          var question = direct[0];
          var missing = c.missingQuestions || {};
          var target = url;
          if (section) {
            target += '#' + section.anchor;
            summary = (c.type === '教材' ? '教材小节：' : '课件小节：') + section.title;
          } else if (question) {
            target += '#question-' + question.number;
            summary = '第 ' + question.number + ' 题 · ' + question.labels.join('、') +
              (missing[question.number] ? ' · 题干缺失' : '');
          } else if (groups.length) {
            summary = '各考点分布在不同题目，可按题号查看。';
          }
          if (result.textOnly && !question && !groups.length) {
            var body = (GYS.bodies || {})[c.id] || '';
            var hit = words.find(function (word) { return body.toLowerCase().includes(word); });
            if (hit) {
              var offset = body.toLowerCase().indexOf(hit);
              var start = Math.max(0, offset - 26);
              var end = Math.min(body.length, offset + hit.length + 42);
              summary = (start ? '…' : '') + body.slice(start, end) + (end < body.length ? '…' : '');
            }
          }
          var termLabel = c.answer ? '考试时间：' : '学期：';
          var meta = c.answer || '难度：' + c.difficulty;
          if (c.answerSource) meta += '（' + c.answerSource + '）';
          var completeness = c.completeness ? '<span class="sep">·</span><span>' + esc(c.completeness) + '</span>' : '';
          var card = '<a class="content-card result-card" href="' + esc(target) + '">' +
            '<div class="cc-head">' +
            '<h3 class="cc-title">' + highlight(c.title, query.effective) + '</h3>' +
            '<span class="cc-type"><span class="tag">' + esc(c.type) + '</span>' +
            (result.textOnly ? '<span class="tag">正文命中</span>' : '') + '</span></div>' +
            '<p class="cc-abstract">' + highlight(summary, query.effective) + '</p>' +
            '<div class="cc-meta"><span class="src">来源：' + esc(c.source) + '</span><span class="sep">·</span>' +
            '<span>' + termLabel + esc(c.term) + '</span><span class="sep">·</span><span>' + esc(meta) + '</span>' +
            completeness + '</div>' +
            '<span class="cc-view">查看 <span class="arr">→</span></span></a>';
          function questionLink(item, label) {
            var text = (label ? label + ' · ' : '') + '第 ' + item.number + ' 题' +
              (missing[item.number] ? '（题干缺失）' : '');
            return '<a href="' + esc(url + '#question-' + item.number) + '">' + esc(text) + '</a>';
          }
          if (groups.length) {
            return '<div>' + card + '<nav class="quick-links question-result-links" aria-label="各考点对应的题目">' +
              groups.map(function (group) {
                return group.questions.map(function (item) { return questionLink(item, group.label); }).join('');
              }).join('') + '</nav></div>';
          }
          if (direct.length < 2) return card;
          return '<div>' + card + '<nav class="quick-links question-result-links" aria-label="匹配的题目">' +
            direct.map(function (item) { return questionLink(item, ''); }).join('') + '</nav></div>';
        }).join('');
      }
      // 每组计数以其他组的选项为条件，保留可追加的同组选项。
      facets.forEach(function (facet) {
        var key = facet[0];
        var options = data.filter(function (c) { return matchesFilters(c, key); });
        buildFacet(options, key, facet[1], $('#sf-' + key));
      });
      if (updateUrl) {
        try {
          history.replaceState(null, '', location.pathname + qs);
        } catch (e) {}
      }
    };

    function clearFilters() {
      facets.forEach(function (facet) { state[facet[0]] = []; });
      render(true);
    }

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
    $('#search-active-filters').addEventListener('click', function (event) {
      var button = event.target.closest('[data-remove-facet]');
      if (!button) return;
      var key = button.dataset.removeFacet;
      state[key] = state[key].filter(function (value) { return value !== button.dataset.value; });
      render(true);
      var next = $('#search-active-filters button');
      (next || input).focus();
    });
    var sidebar = $('#search-facets');
    if (sidebar) sidebar.addEventListener('click', function (e) {
      var b = e.target.closest('#search-clear');
      if (!b) return;
      clearFilters();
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
      query = resolveQuery(input.value.trim());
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
        btn.querySelector('.btn-label').textContent = open
          ? (btn.dataset.openLabel || '收起解析') : (btn.dataset.closeLabel || '展开解析');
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


  document.addEventListener('DOMContentLoaded', function () {
    initHeader();
    initLearningPosition();
    initFavorites();
    initMistakeDialog();
    initFavoritesPage();
    initChecklist();
    updateHubStats();
    initContinue();
    initListFilters();
    initSearch();
    initResultReturn();
    initSolution();
    initAudio();
    initLightbox();
    initToc();
    initGlobals();
  });

  // 供页面内联调用
  window.GYSUI = { toast: toast, contentUrl: contentUrl };
})();
