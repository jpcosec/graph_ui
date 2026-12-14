(function (globalScope) {
  'use strict';

  var HOTKEY_ROWS = [
    ['Buscar nodo', 'Ctrl+F · /'],
    ['Borrar selección', 'Delete · Backspace'],
    ['Agregar hijo', 'Tab'],
    ['Agregar hermano', 'Enter'],
    ['Link horizontal', 'L'],
    ['Collapse/expand', 'Space'],
    ['Layouts', '1 · 2 · 3'],
    ['Centrar en nodo', 'F'],
    ['Cancelar modo', 'Esc'],
    ['Ayuda', '?']
  ];

  function isEditableTarget(target) {
    if (!target) return false;
    var tagName = target.tagName ? target.tagName.toLowerCase() : '';
    if (tagName === 'input' || tagName === 'textarea' || tagName === 'select') {
      return true;
    }
    return !!target.isContentEditable;
  }

  function isWithinScope(scopeElement, target) {
    if (!scopeElement || !target || typeof scopeElement.contains !== 'function') {
      return true;
    }
    if (target === document.body || target === document.documentElement) {
      return true;
    }
    return scopeElement.contains(target);
  }

  function ensureOverlay(documentRef) {
    var overlay = documentRef.querySelector('[data-testid="hotkey-overlay"]');
    if (overlay) return overlay;

    overlay = documentRef.createElement('div');
    overlay.setAttribute('data-testid', 'hotkey-overlay');
    overlay.setAttribute('aria-hidden', 'true');
    overlay.style.cssText = [
      'position:fixed',
      'inset:0',
      'display:none',
      'align-items:center',
      'justify-content:center',
      'padding:24px',
      'background:rgba(10,10,15,.72)',
      'z-index:9999'
    ].join(';');

    var panel = documentRef.createElement('div');
    panel.setAttribute('role', 'dialog');
    panel.setAttribute('aria-modal', 'false');
    panel.setAttribute('aria-label', 'Atajos de teclado');
    panel.style.cssText = [
      'width:min(520px, 100%)',
      'max-height:min(80vh, 640px)',
      'overflow:auto',
      'background:linear-gradient(180deg, rgba(18,18,26,.98), rgba(10,10,15,.98))',
      'border:1px solid rgba(212,165,116,.18)',
      'border-radius:14px',
      'box-shadow:0 18px 48px rgba(0,0,0,.45)',
      'padding:18px',
      'color:#f5f0e8',
      'font-family:Inter, sans-serif'
    ].join(';');

    var title = documentRef.createElement('div');
    title.textContent = 'Atajos globales';
    title.style.cssText = 'font-size:16px;font-weight:600;margin-bottom:12px;color:#f5f0e8;';
    panel.appendChild(title);

    var list = documentRef.createElement('div');
    list.style.cssText = 'display:grid;grid-template-columns:minmax(0,1fr) auto;gap:10px 14px;';

    HOTKEY_ROWS.forEach(function (row) {
      var label = documentRef.createElement('div');
      label.textContent = row[0];
      label.style.cssText = 'color:rgba(245,240,232,.82);font-size:14px;';
      list.appendChild(label);

      var key = documentRef.createElement('div');
      key.textContent = row[1];
      key.style.cssText = 'font-family:"JetBrains Mono", monospace;font-size:12px;color:#d4a574;white-space:nowrap;';
      list.appendChild(key);
    });

    panel.appendChild(list);
    overlay.appendChild(panel);

    overlay.addEventListener('click', function (event) {
      if (event.target === overlay) {
        hideOverlay(overlay);
      }
    });

    documentRef.body.appendChild(overlay);
    return overlay;
  }

  function showOverlay(overlay) {
    overlay.style.display = 'flex';
    overlay.setAttribute('aria-hidden', 'false');
  }

  function hideOverlay(overlay) {
    overlay.style.display = 'none';
    overlay.setAttribute('aria-hidden', 'true');
  }

  function callHandler(handler) {
    if (typeof handler === 'function') {
      handler();
    }
  }

  function initHotkeys(options) {
    options = options || {};

    if (typeof document === 'undefined') {
      return function noopCleanup() {};
    }

    var scopeElement = options.element || document.body;
    var overlay = ensureOverlay(document);

    function toggleHelp() {
      var isVisible = overlay.style.display !== 'none';
      if (isVisible) {
        hideOverlay(overlay);
      } else {
        showOverlay(overlay);
      }
      callHandler(options.onHelp);
    }

    var plainActions = {
      '/': options.onSearch,
      Delete: options.onDelete,
      Backspace: options.onDelete,
      Tab: options.onAddChild,
      Enter: options.onAddSibling,
      ' ': options.onCollapse,
      Spacebar: options.onCollapse,
      '?': toggleHelp
    };
    var lowerActions = {
      l: options.onLinkHorizontal,
      f: options.onFocus
    };

    function shouldIgnore(event, target) {
      if (!isWithinScope(scopeElement, target)) return true;
      if (isEditableTarget(target)) return true;
      return !!(event.repeat && (event.key === ' ' || event.key === 'Spacebar'));
    }
    function dispatchKey(event, key, lowerKey) {
      var plain = !event.ctrlKey && !event.metaKey && !event.altKey;
      if ((event.ctrlKey || event.metaKey) && lowerKey === 'f') {
        callHandler(options.onSearch);
        return true;
      }
      if (key === 'Escape') {
        hideOverlay(overlay);
        callHandler(options.onCancel);
        return true;
      }
      if (plain && ['1', '2', '3'].includes(key)) {
        callHandler(function () { if (typeof options.onLayout === 'function') options.onLayout(Number(key)); });
        return true;
      }
      if (!plain) return false;
      var handler = plainActions[key] || lowerActions[lowerKey];
      var matched = (key in plainActions) || (lowerKey in lowerActions);
      if (handler) callHandler(handler);
      return matched;
    }
    function onKeyDown(event) {
      var target = event.target || document.activeElement;
      if (shouldIgnore(event, target)) return;
      var key = event.key;
      var lowerKey = typeof key === 'string' ? key.toLowerCase() : '';
      if (dispatchKey(event, key, lowerKey)) {
        event.preventDefault();
      }
    }

    document.addEventListener('keydown', onKeyDown);

    return function cleanupHotkeys() {
      document.removeEventListener('keydown', onKeyDown);
    };
  }

  globalScope.initHotkeys = initHotkeys;

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = initHotkeys;
    module.exports.initHotkeys = initHotkeys;
  }
})(typeof window !== 'undefined' ? window : globalThis);
