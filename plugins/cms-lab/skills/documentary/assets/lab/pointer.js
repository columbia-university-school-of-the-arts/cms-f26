// Drawn on every page of a replayed take: a pointer that follows the mouse,
// a ring on each click, and window.__cmsLabel(text) for a caption at the foot.
(() => {
  if (window.__cmsPointerInstalled) return;
  window.__cmsPointerInstalled = true;
  const Z = '2147483647';
  let pointer = null;
  let label = null;
  let labelTimer = null;
  let last = { x: window.innerWidth / 2, y: window.innerHeight / 2 };

  function mount() {
    const root = document.body || document.documentElement;
    if (!root || document.getElementById('cms-pointer')) return;
    pointer = document.createElement('div');
    pointer.id = 'cms-pointer';
    pointer.innerHTML =
      '<svg width="32" height="32" viewBox="0 0 32 32" xmlns="http://www.w3.org/2000/svg">' +
      '<path d="M3 2 L3 26 L9.5 19.5 L14 29 L18 27 L13.5 18 L22 18 Z" ' +
      'fill="#111" stroke="#fff" stroke-width="2" stroke-linejoin="round"/></svg>';
    Object.assign(pointer.style, {
      position: 'fixed', left: '0', top: '0', width: '32px', height: '32px',
      pointerEvents: 'none', zIndex: Z,
      transform: `translate(${last.x}px, ${last.y}px)`,
      filter: 'drop-shadow(0 1px 2px rgba(0,0,0,.5))',
    });
    label = document.createElement('div');
    label.id = 'cms-label';
    Object.assign(label.style, {
      position: 'fixed', left: '50%', bottom: '150px', transform: 'translateX(-50%)',
      padding: '10px 18px', borderRadius: '8px', background: 'rgba(0,0,0,.75)',
      color: '#fff', font: '600 26px/1.2 system-ui, sans-serif', pointerEvents: 'none',
      zIndex: Z, opacity: '0', transition: 'opacity .15s', whiteSpace: 'nowrap',
    });
    root.appendChild(pointer);
    root.appendChild(label);
  }

  function ring(x, y) {
    const root = document.body || document.documentElement;
    if (!root) return;
    const r = document.createElement('div');
    Object.assign(r.style, {
      position: 'fixed', left: `${x - 22}px`, top: `${y - 22}px`, width: '44px', height: '44px',
      borderRadius: '50%', border: '4px solid #ffcc00', boxSizing: 'border-box',
      pointerEvents: 'none', zIndex: Z, transition: 'transform .5s ease-out, opacity .5s ease-out',
    });
    root.appendChild(r);
    requestAnimationFrame(() => {
      r.style.transform = 'scale(2.2)';
      r.style.opacity = '0';
    });
    setTimeout(() => r.remove(), 600);
  }

  window.addEventListener('mousemove', (e) => {
    last = { x: e.clientX, y: e.clientY };
    mount();
    if (pointer) pointer.style.transform = `translate(${e.clientX}px, ${e.clientY}px)`;
  }, true);
  window.addEventListener('mousedown', (e) => { mount(); ring(e.clientX, e.clientY); }, true);

  window.__cmsLabel = (text) => {
    mount();
    if (!label) return;
    label.textContent = text;
    label.style.opacity = '1';
    clearTimeout(labelTimer);
    labelTimer = setTimeout(() => { label.style.opacity = '0'; }, 1200);
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', mount);
  } else {
    mount();
  }
})();
