// Promo image size unit conversion display logic
window.addEventListener('DOMContentLoaded', function() {
  const unitSelect = document.getElementById('promo-size-unit');
  const sizeDisplay = document.getElementById('promo-size-values');
  if (unitSelect && sizeDisplay) {
    // Get initial px values from the display string (e.g., "1280 x 150")
    function getPxValues() {
      const text = sizeDisplay.getAttribute('data-px') || sizeDisplay.textContent;
      const match = text.match(/(\d+)\s*[xX]\s*(\d+)/);
      if (match) {
        return { width: parseInt(match[1], 10), height: parseInt(match[2], 10) };
      }
      return { width: 1280, height: 150 }; // fallback
    }
    // Store px values in a data attribute for reference
    const pxVals = getPxValues();
    sizeDisplay.setAttribute('data-px', `${pxVals.width} x ${pxVals.height}`);

    function updateDisplay(unit) {
      const { width, height } = getPxValues();
      let w = '', h = '';
      if (unit === 'px') {
        w = `${width}px`;
        h = `${height}px`;
        sizeDisplay.textContent = `${w} x ${h}`;
      } else if (unit === '%') {
        w = '100%';
        h = `${((height/width)*100).toFixed(2)}%`;
        sizeDisplay.textContent = `${w} x ${h}`;
      } else if (unit === 'vwvh') {
        // vw: width as % of 1280px, vh: height as % of 720px
        w = `${(width/1280*100).toFixed(2)}vw`;
        h = `${(height/720*100).toFixed(2)}vh`;
        sizeDisplay.textContent = `${w} x ${h}`;
      }
    }
    unitSelect.addEventListener('change', function() {
      updateDisplay(this.value);
    });
    // Set initial display
    updateDisplay(unitSelect.value);
  }
});
  // Save promo link via AJAX
  const saveLinkBtn = document.getElementById('save-link');
  if (saveLinkBtn) {
    saveLinkBtn.addEventListener('click', function() {
      const link = document.getElementById('promo-link').value;
      fetch('/header_editor/set_promo_link', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ promo_link: link })
      })
      .then(r => r.json())
      .then(() => {
        // Optionally, update preview
        if (typeof reloadHeaderPreview === 'function') reloadHeaderPreview();
      });
    });
  }
  // Sync color picker and hex input
  const colorHex = document.getElementById('color-hex');
  const colorPicker = document.getElementById('color-picker');
  if (colorHex && colorPicker) {
    colorHex.addEventListener('input', function() {
      if (this.value.match(/^#([0-9a-fA-F]{6})$/)) {
        colorPicker.value = this.value;
      }
    });
    colorPicker.addEventListener('input', function() {
      colorHex.value = this.value;
    });
  }
// editor.js: Arrow cluster movement logic and background color logic are commented out for now.
/*
window.addEventListener('DOMContentLoaded', function() {
  // Overlay invisible buttons on the arrow cluster image
  const overlay = document.getElementById('arrow-overlay');
  if (overlay) {
    overlay.innerHTML = `
      <button class="arrow-btn" id="arrow-up"    style="position:absolute; left:40px; top:0; width:20px; height:40px; opacity:0; cursor:pointer;"></button>
      <button class="arrow-btn" id="arrow-down"  style="position:absolute; left:40px; top:60px; width:20px; height:40px; opacity:0; cursor:pointer;"></button>
      <button class="arrow-btn" id="arrow-left"  style="position:absolute; left:0; top:40px; width:40px; height:20px; opacity:0; cursor:pointer;"></button>
      <button class="arrow-btn" id="arrow-right" style="position:absolute; left:60px; top:40px; width:40px; height:20px; opacity:0; cursor:pointer;"></button>
    `;
    overlay.style.position = 'absolute';
    overlay.style.left = 0;
    overlay.style.top = 0;
    overlay.style.width = '100px';
    overlay.style.height = '100px';
    overlay.style.pointerEvents = 'none';
    // Enable pointer events for children
    Array.from(overlay.children).forEach(btn => btn.style.pointerEvents = 'auto');

    function reloadHeaderPreview() {
      fetch('/header_editor/email_header')
        .then(r => r.text())
        .then(html => {
          document.getElementById('header-preview').innerHTML = html;
        });
    }

    function moveArrow(direction) {
      const moveBy = parseInt(document.getElementById('move-by').value, 10);
      const target = document.getElementById('move-target').value;
      let dx = 0, dy = 0;
      if (direction === 'up') dy = -moveBy;
      if (direction === 'down') dy = moveBy;
      if (direction === 'left') dx = -moveBy;
      if (direction === 'right') dx = moveBy;
      fetch('/header_editor/get_config')
        .then(r => r.json())
        .then(config => {
          if (!config[`${target}_offset`]) config[`${target}_offset`] = {x:0, y:0};
          config[`${target}_offset`].x += dx;
          config[`${target}_offset`].y += dy;
          return fetch('/header_editor/set_config', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(config)
          });
        })
        .then(() => reloadHeaderPreview());
    }

    document.getElementById('arrow-up').onclick    = () => moveArrow('up');
    document.getElementById('arrow-down').onclick  = () => moveArrow('down');
    document.getElementById('arrow-left').onclick  = () => moveArrow('left');
    document.getElementById('arrow-right').onclick = () => moveArrow('right');
  }

  // Show/hide background color panel
  const bgBtn = document.getElementById('bg-color-btn');
  const bgPanel = document.getElementById('bg-color-panel');
  if (bgBtn && bgPanel) {
    bgBtn.addEventListener('click', function() {
      if (bgPanel.style.display === 'none' || bgPanel.style.display === '') {
        bgPanel.style.display = 'block';
      } else {
        bgPanel.style.display = 'none';
      }
    });
  }
  // Apply background color change
  const applyColorBtn = document.getElementById('apply-color');
  if (applyColorBtn) {
    applyColorBtn.addEventListener('click', function() {
      const color = document.getElementById('color-hex').value;
      const radios = document.getElementsByName('bg-target');
      let target = 'header';
      for (const r of radios) { if (r.checked) target = r.value; }
      fetch('/header_editor/get_config')
        .then(r => r.json())
        .then(config => {
          if (target === 'header') config.header_bg = color;
          else if (target === 'logo') config.logo_bg = color;
          else if (target === 'promo') config.promo_bg = color;
          return fetch('/header_editor/set_config', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(config)
          });
        })
        .then(() => reloadHeaderPreview());
    });
  }
});
*/
