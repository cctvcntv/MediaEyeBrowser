(function(){try{
  var step = STEPPX * (0.85 + Math.random()*0.30);
  var moved = false;
  try {
    var d = document.scrollingElement || document.documentElement;
    var before = d.scrollTop;
    window.scrollBy(0, step);
    if (d.scrollTop > before + 2) moved = true;
  } catch(e) {}
  if (!moved) {
    try {
      var all = document.querySelectorAll('div,main,section,article,ul');
      var best = null, bestH = 0;
      for (var i = 0; i < all.length; i++) {
        var e = all[i], r = e.getBoundingClientRect();
        if (r.width < 200 || r.height < 200) continue;
        var oy = getComputedStyle(e).overflowY;
        if (oy !== 'auto' && oy !== 'scroll' && oy !== 'overlay') continue;
        if (e.scrollHeight <= e.clientHeight + 150) continue;
        if (e.scrollHeight - e.clientHeight - e.scrollTop <= 80) continue;
        if (e.clientHeight > bestH) { best = e; bestH = e.clientHeight; }
      }
      if (best) {
        var b0 = best.scrollTop;
        best.scrollTop = b0 + step;
        if (best.scrollTop > b0 + 2) moved = true;
      }
    } catch(e) {}
  }
  if (!moved) {
    try { document.dispatchEvent(new WheelEvent('wheel', {deltaY: step, bubbles: true, cancelable: true})); moved = true; } catch(e) {}
  }
  try {
    var dd = document.scrollingElement || document.documentElement;
    window.__asLast = {step: Math.round(step), moved: moved, y: Math.round(dd.scrollTop || 0)};
  } catch(e) {}
  return moved ? Math.round(step) : -1;
} catch(e) { return -2; }})()
