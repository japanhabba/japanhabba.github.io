/* Stage schedule (#stages). Data comes from schedule-data.js (window.JH_SCHEDULE), built by tools/build_schedule.py. */
(function () {
  var root = document.getElementById('schedule-app');
  var data = window.JH_SCHEDULE;
  if (!root || !data) return;

  // Banner (images/schedule/stages/), tagline, place and colours follow the Canva "JH Program Guide".
  // The colours are the [data-stage] blocks in schedule.css.
  var STAGES = [
    { id: 'all', name: 'All stages' },
    { id: 'butai', name: 'Butai', w: 956, tag: 'The all day performance stage', place: 'Main stage, beside the food court' },
    { id: 'live', name: 'Habba Live', w: 836, tag: 'Event Pro Concert & Morning Celebrity Talk Shows', place: 'Maanikya Hall' },
    { id: 'dojo', name: 'Dojo', w: 632, tag: 'Hands-on Workshop Galore!', place: 'Exhibition hall' },
    { id: 'panel', name: 'Panel', w: 942, tag: 'Presentations and Deep-dives' },
    { id: 'meet', name: 'Meet & Greet', w: 924, place: 'VIP zone, on the way to Versus' },
    { id: 'versus', name: 'Versus Main', tag: 'The Versus Festival: India\u2019s largest esports event', tba: true },
    { id: 'pools', name: 'Versus Pools', tag: 'The Versus Festival tournament pools', tba: true },
    { id: 'pokemon', name: 'Pok\u00E9mon', tag: 'Fan-run stage for Pok\u00E9mon fans', tba: true }
  ];
  var section = document.getElementById('stages');
  var DAYS = [
    { id: 'sat', short: 'Sat', date: '9 January', label: 'Saturday 9 January' },
    { id: 'sun', short: 'Sun', date: '10 January', label: 'Sunday 10 January' }
  ];

  // Rows tagged "hide" follow the same rule as the guest cards: shown locally, with ?show=all,
  // or alone through the unlisted review link. Hidden rows are never put in the page.
  var html = document.documentElement.classList;
  function visible(e) {
    if (!e.hide) return true;
    return html.contains('is-local') || html.contains('show-guests') || html.contains('review-' + e.hide);
  }
  var events = data.filter(visible);

  function fmt(t) {
    var p = t.split(':'), h = +p[0], m = p[1];
    return (h % 12 || 12) + ':' + m + '\u00A0' + (h < 12 ? 'AM' : 'PM');
  }
  function mins(t) { var p = t.split(':'); return +p[0] * 60 + +p[1]; }
  function dur(e) {
    var d = mins(e.end) - mins(e.start);
    if (d <= 0) return '';
    return d >= 60 ? (Math.floor(d / 60) + ' hr' + (d % 60 ? ' ' + (d % 60) + ' min' : '')) : d + ' min';
  }
  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }
  function svgChevron() {
    var s = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    s.setAttribute('class', 'sch-chev'); s.setAttribute('viewBox', '0 0 24 24'); s.setAttribute('fill', 'none');
    s.setAttribute('stroke', 'currentColor'); s.setAttribute('stroke-width', '2.5'); s.setAttribute('aria-hidden', 'true');
    var p = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    p.setAttribute('stroke-linecap', 'round'); p.setAttribute('stroke-linejoin', 'round'); p.setAttribute('d', 'M19 9l-7 7-7-7');
    s.appendChild(p);
    return s;
  }

  // Defaults: Saturday, Butai; on the second day of the festival open Sunday.
  var now = new Date();
  var state = { day: (now.getFullYear() === 2027 && now.getMonth() === 0 && now.getDate() === 10) ? 'sun' : 'sat', stage: 'butai' };
  var m = /^#(?:schedule|stages)(?:-(sat|sun))?(?:-(all|butai|live|dojo|panel|meet|versus|pools|pokemon))?$/.exec(location.hash);
  if (m) { if (m[1]) state.day = m[1]; if (m[2]) state.stage = m[2]; }

  function forView(day, stage) {
    return events.filter(function (e) { return e.day === day && (stage === 'all' || e.stage === stage); });
  }

  // ----- static shell
  var days = el('div', 'sch-days');
  days.setAttribute('role', 'group'); days.setAttribute('aria-label', 'Day');
  var dayBtns = DAYS.map(function (d) {
    var b = el('button', 'sch-day'); b.type = 'button';
    b.appendChild(document.createTextNode(d.short + ' '));
    b.appendChild(el('small', null, d.date));
    b.addEventListener('click', function () { state.day = d.id; pick(); });
    days.appendChild(b);
    return b;
  });
  var tabs = el('div', 'sch-stages');
  tabs.setAttribute('role', 'tablist'); tabs.setAttribute('aria-label', 'Stage');
  var tabBtns = STAGES.map(function (s) {
    var b = el('button', 'sch-stage'); b.type = 'button'; b.id = 'sch-tab-' + s.id;
    b.setAttribute('role', 'tab'); b.setAttribute('aria-controls', 'sch-panel');
    b.appendChild(el('span', null, s.name));
    b.appendChild(el('span', 'n'));
    b.addEventListener('click', function () { state.stage = s.id; pick(); });
    b.addEventListener('keydown', function (ev) {
      var i = STAGES.indexOf(s), j = ev.key === 'ArrowRight' ? i + 1 : ev.key === 'ArrowLeft' ? i - 1 : -1;
      if (j < 0) return;
      ev.preventDefault();
      j = (j + STAGES.length) % STAGES.length;
      state.stage = STAGES[j].id; render(true); tabBtns[j].focus();
    });
    tabs.appendChild(b);
    return b;
  });
  var controls = el('div', 'sch-controls');
  controls.appendChild(days); controls.appendChild(tabs);
  var panel = el('div'); panel.id = 'sch-panel'; panel.setAttribute('role', 'tabpanel');
  root.appendChild(controls); root.appendChild(panel);

  // Keep the sticky controls just under the site header
  var header = document.querySelector('.jh-header');
  function place() { if (header) root.style.setProperty('--sch-top', header.offsetHeight + 'px'); }
  place(); window.addEventListener('resize', place);

  // After picking a day or stage, jump back to the start of the schedule if the visitor had scrolled down it
  function pick() {
    var y = window.scrollY + root.getBoundingClientRect().top - (header ? header.offsetHeight : 0);
    var below = window.scrollY > y + 1;
    render(true);
    if (below) window.scrollTo({ top: y, behavior: 'instant' });
  }

  function card(e, stageName) {
    var open = !!(e.desc || e.full);
    var concert = e.stage === 'live' && e.badge === 'Habba Live';
    var paid = concert || e.ticket || (e.stage === 'meet' && !e.free); // ticketed sessions get the full lime card
    var wrap = el(open ? 'details' : 'div', 'sch-card' + (paid ? ' concert' : '') + (open && !e.desc ? ' photo-only' : ''));
    var head = el(open ? 'summary' : 'div', open ? null : 'sch-row');
    var text = el('div', 'sch-text');
    var tags = el('div', 'sch-tags');
    if (e.badge && e.badge !== stageName) tags.appendChild(el('span', 'sch-tag', e.badge));
    if (concert || e.ticket) tags.appendChild(el('span', 'sch-tag ticket', 'Habba Live ticket required'));
    else if (e.stage === 'meet' && !e.free) tags.appendChild(el('span', 'sch-tag ticket', 'Meet & Greet ticket required'));
    else tags.appendChild(el('span', 'sch-tag free', 'Free to attend'));
    var d = e.start && e.end && !concert ? dur(e) : '';
    if (d) tags.appendChild(el('span', 'sch-tag dur', d));
    if (tags.childNodes.length) text.appendChild(tags);
    text.appendChild(el('div', 'sch-title', e.title));
    if (e.who && e.who.toLowerCase() !== e.title.toLowerCase()) text.appendChild(el('div', 'sch-who', e.who));
    head.appendChild(text);
    var imgs = e.img ? [].concat(e.img) : [];
    if (imgs.length) {
      head.classList.add('has-img');
      var th = el('span', 'sch-thumb' + (imgs.length > 1 ? ' two' : ''));
      imgs.slice(0, 2).forEach(function (src) {
        var im = el('img'); im.src = src; im.alt = ''; im.loading = 'lazy'; im.width = 120; im.height = 120; im.decoding = 'async';
        if (e.full) { // phones show the whole photo across the card instead of the square thumbnail
          var pic = el('picture'), so = el('source');
          so.media = '(max-width: 639px)'; so.srcset = e.full;
          if (e.size) { so.width = e.size[0]; so.height = e.size[1]; }
          pic.appendChild(so); pic.appendChild(im); im = pic;
        }
        th.appendChild(im);
      });
      head.appendChild(th);
    }
    if (open) head.appendChild(svgChevron());
    else if (imgs.length) head.appendChild(el('span', 'sch-chev')); // keeps thumbnails aligned with expandable cards
    wrap.appendChild(head);
    if (open) {
      var body = el('div', 'sch-desc');
      if (e.full) {
        var fi = el('img', 'sch-full'); fi.src = e.full; fi.alt = e.title; fi.loading = 'lazy'; fi.decoding = 'async';
        body.appendChild(fi);
      }
      (e.desc || '').split(/\n+/).forEach(function (line) {
        line = line.trim();
        if (!line) return;
        var sub = /^\[(.+)\]$/.exec(line);
        body.appendChild(el('p', sub ? 'sub' : null, sub ? sub[1] : line));
      });
      wrap.appendChild(body);
    }
    return wrap;
  }

  // A line in the timeline that isn't a session (e.g. the stage closing)
  function notice(e) {
    var n = el('div', 'sch-notice');
    n.appendChild(el('b', null, e.title));
    if (e.desc) n.appendChild(el('span', null, e.desc));
    return n;
  }
  function sessions(list) { return list.filter(function (e) { return !e.notice; }); }


  // ----- All stages side by side: one column per stage, blocks placed by time of day
  var PX = 2.4; // pixels per minute
  function grid(list, day) {
    var cols = STAGES.filter(function (s) { return s.id !== 'all' && list.some(function (e) { return e.stage === s.id; }); });
    var timed = list.filter(function (e) { return e.start; });
    var t0 = Math.floor(Math.min.apply(null, timed.map(function (e) { return mins(e.start); })) / 60) * 60;
    var t1 = Math.ceil(Math.max.apply(null, timed.map(function (e) { return mins(e.end || e.start); })) / 60) * 60;
    var head = el('div', 'sch-head');
    head.appendChild(el('h3', null, 'All stages \u00B7 ' + day.label));
    head.appendChild(el('span', 'sch-meta', 'Tap a session to see its details'));
    panel.appendChild(head);

    var wrap = el('div', 'sch-grid-wrap');
    var g = el('div', 'sch-grid');
    g.style.setProperty('--cols', cols.length);
    g.appendChild(el('div', 'sch-gh sch-gh-time'));
    cols.forEach(function (s) { var h = el('div', 'sch-gh', s.name); h.setAttribute('data-col', s.id); g.appendChild(h); });
    var body = el('div', 'sch-gbody'); body.style.height = (t1 - t0) * PX + 'px';
    var times = el('div', 'sch-gtimes');
    for (var t = t0; t <= t1; t += 30) {
      var y = (t - t0) * PX;
      var line = el('div', 'sch-gline' + (t % 60 ? ' half' : '')); line.style.top = y + 'px'; body.appendChild(line);
      if (t % 60 === 0 && t < t1) { var lab = el('span', null, fmt(Math.floor(t / 60) + ':00').replace(':00\u00A0', '\u00A0')); lab.style.top = y + 'px'; times.appendChild(lab); }
    }
    body.appendChild(times);
    cols.forEach(function (s, ci) {
      var col = el('div', 'sch-gcol'); col.setAttribute('data-col', s.id);
      col.style.gridColumn = String(ci + 2);
      var items = list.filter(function (e) { return e.stage === s.id; });
      // Habba Live evening concert: one block for all the acts
      var concert = items.filter(function (e) { return e.badge === 'Habba Live' && e.start; });
      items = items.filter(function (e) { return concert.indexOf(e) < 0; });
      if (concert.length) items.push({ start: concert[0].start, end: concert[0].end, stage: s.id, title: 'Habba Live concert', who: concert.map(function (e) { return e.title; }).join(', '), concert: true, first: concert[0] });
      items.forEach(function (e, i) {
        if (!e.start) return;
        var end = e.end || e.start;
        if (e.notice) { // e.g. stage closes: shade until the next session
          var next = items.filter(function (x) { return x.start && mins(x.start) > mins(e.start); }).sort(function (a, b) { return mins(a.start) - mins(b.start); })[0];
          end = next ? next.start : (Math.floor(t1 / 60) + ':00');
        }
        var top = (mins(e.start) - t0) * PX, h = Math.max((mins(end) - mins(e.start)) * PX, 14);
        var b = el(e.notice ? 'div' : 'button', 'sch-gev' + (e.notice ? ' notice' : '') + (e.concert || (e.stage === 'meet' && !e.free) ? ' concert' : '') + (h < 34 ? ' tiny' : ''));
        if (!e.notice) b.type = 'button';
        b.style.top = top + 'px'; b.style.height = h + 'px';
        b.title = fmt(e.start) + (e.end ? ' \u2013 ' + fmt(e.end) : '') + '  ' + e.title + (e.who && !e.concert ? ' (' + e.who + ')' : '');
        var tl = el('span', 'sch-gev-t', fmt(e.start).replace('\u00A0AM', '').replace('\u00A0PM', ''));
        b.appendChild(tl);
        b.appendChild(el('span', 'sch-gev-n', e.title));
        if (e.concert) b.appendChild(el('span', 'sch-gev-w', e.who));
        if (!e.notice) b.addEventListener('click', function () { jump(e.first || e); });
        col.appendChild(b);
      });
      body.appendChild(col);
    });
    // a line at the current time during the festival
    var now = new Date(), today = now.getFullYear() === 2027 && now.getMonth() === 0 && now.getDate() === (day.id === 'sat' ? 9 : 10);
    var nm = now.getHours() * 60 + now.getMinutes();
    if (today && nm >= t0 && nm <= t1) { var nl = el('div', 'sch-gnow'); nl.style.top = (nm - t0) * PX + 'px'; body.appendChild(nl); }
    g.appendChild(body);
    wrap.appendChild(g);
    panel.appendChild(wrap);
    var tba = STAGES.filter(function (s) { return s.tba && cols.indexOf(s) < 0; }).map(function (s) { return s.name; });
    if (tba.length) panel.appendChild(el('p', 'sch-foot', (tba.length > 1 ? tba.slice(0, -1).join(', ') + ' and ' + tba[tba.length - 1] : tba[0]) + ': schedule to be announced.'));
    panel.appendChild(el('p', 'sch-foot', 'Timings may change on the day. Check back here for the latest.'));
  }
  // From the grid to that session's card on its own stage tab, opened
  function jump(e) {
    state.stage = e.stage; render(true);
    var li = document.getElementById('sch-ev-' + events.indexOf(e));
    if (!li) return;
    var d = li.querySelector('details'); if (d) d.open = true;
    var off = (header ? header.offsetHeight : 0) + controls.offsetHeight + 16;
    window.scrollTo({ top: window.scrollY + li.getBoundingClientRect().top - off, behavior: 'instant' });
  }

  function render(fromUser) {
    DAYS.forEach(function (d, i) { dayBtns[i].setAttribute('aria-pressed', String(d.id === state.day)); });
    STAGES.forEach(function (s, i) {
      var sel = s.id === state.stage;
      tabBtns[i].setAttribute('aria-selected', String(sel));
      tabBtns[i].tabIndex = sel ? 0 : -1;
      tabBtns[i].lastChild.textContent = s.tba && !forView(state.day, s.id).length ? 'TBA' : sessions(forView(state.day, s.id)).length;
    });
    var cur = tabBtns[STAGES.map(function (x) { return x.id; }).indexOf(state.stage)];
    tabs.scrollLeft = cur.offsetLeft - (tabs.clientWidth - cur.offsetWidth) / 2; // keep the chosen tab in view on narrow screens
    panel.setAttribute('aria-labelledby', 'sch-tab-' + state.stage);
    panel.textContent = '';
    section.setAttribute('data-stage', state.stage);

    var list = forView(state.day, state.stage);
    var day = DAYS.filter(function (d) { return d.id === state.day; })[0];
    if (state.stage === 'all') { grid(list, day); if (fromUser && history.replaceState) history.replaceState(null, '', '#stages-' + state.day + '-all'); return; }
    var stage = STAGES.filter(function (s) { return s.id === state.stage; })[0];

    var banner = el('div', 'sch-banner');
    if (stage.w) {
      var bi = el('img'); bi.src = 'images/schedule/stages/' + stage.id + '.webp'; bi.alt = ''; bi.width = stage.w; bi.height = 164; bi.decoding = 'async';
      banner.appendChild(bi);
    } else banner.appendChild(el('span', 'sch-pill', stage.name)); // no designed banner yet
    panel.appendChild(banner);
    if (stage.tag) panel.appendChild(el('p', 'sch-tagline', stage.tag));
    if (stage.place) panel.appendChild(el('p', 'sch-place', stage.place));

    var head = el('div', 'sch-head');
    head.appendChild(el('h3', null, stage.name + ' \u00B7 ' + day.label));
    var timed = list.filter(function (e) { return e.start && e.end; });
    var count = sessions(list).length;
    var meta = stage.tba && !count ? 'Schedule TBA' : count + (count === 1 ? ' session' : ' sessions');
    if (timed.length) {
      var first = timed.reduce(function (a, e) { return mins(e.start) < mins(a) ? e.start : a; }, timed[0].start);
      var last = timed.reduce(function (a, e) { return mins(e.end) > mins(a) ? e.end : a; }, timed[0].end);
      meta += ' \u00B7 ' + fmt(first) + ' \u2013 ' + fmt(last);
    }
    head.appendChild(el('span', 'sch-meta', meta));
    panel.appendChild(head);

    if (!list.length) {
      panel.appendChild(el('p', 'sch-empty', stage.tba ? 'Schedule to be announced. Check back soon.' : 'Nothing scheduled here on this day.'));
    } else {
      var ol = el('ol', 'sch-list');
      list.forEach(function (e, i) {
        var li = el('li', 'sch-item'); li.id = 'sch-ev-' + events.indexOf(e);
        var t = el('div', 'sch-time');
        var prev = list[i - 1];
        if (e.badge === 'Habba Live' && prev && prev.badge === 'Habba Live') {
          // same concert as the row above: the 6-10 PM slot is shown once, on the first act
        } else if (e.notice) {
          t.appendChild(el('b', null, fmt(e.start)));
        } else if (e.start && e.end) {
          t.appendChild(el('b', null, fmt(e.start)));
          t.appendChild(el('span', null, 'to ' + fmt(e.end)));
        } else if (e.start) { // no end time given
          t.appendChild(el('b', null, fmt(e.start)));
          t.appendChild(el('span', null, 'onwards'));
        } else {
          t.className += ' tbc';
          t.appendChild(el('b', null, 'Time TBC'));
        }
        li.appendChild(t); li.appendChild(e.notice ? notice(e) : card(e, stage.name));
        ol.appendChild(li);
      });
      panel.appendChild(ol);
    }
    panel.appendChild(el('p', 'sch-foot', 'Timings may change on the day. Check back here for the latest.'));

    if (fromUser && history.replaceState) history.replaceState(null, '', '#stages-' + state.day + '-' + state.stage);
  }

  render(false);
  // Shared links like #stages-sun-live (or the older #schedule-sun-live). Content above the schedule
  // changes height while the page loads, so hold the position until it settles or the visitor takes over.
  if (m) {
    var checks = 0, held = true;
    var release = function () { held = false; };
    ['wheel', 'touchstart', 'pointerdown', 'keydown'].forEach(function (t) {
      window.addEventListener(t, release, { passive: true, once: true });
    });
    var hold = function () {
      if (!held) return;
      var want = parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop) || 0;
      if (Math.abs(section.getBoundingClientRect().top - want) > 2) section.scrollIntoView({ behavior: 'instant' });
      if (document.readyState !== 'complete' || ++checks < 30) setTimeout(hold, 100);
    };
    hold();
  }
})();
