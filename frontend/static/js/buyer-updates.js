document.addEventListener('DOMContentLoaded', () => {
  const form = document.querySelector('#catalog-filter-form');
  const grid = document.querySelector('#catalog-product-grid');
  const search = document.querySelector('#catalog-search-input');
  if (!form || !grid) return;
  const chips = document.createElement('div');
  chips.className = 'active-filter-chips';
  chips.setAttribute('aria-label', 'Active filters');
  grid.before(chips);
  function render() {
    chips.replaceChildren();
    form.querySelectorAll('input:checked').forEach(input => {
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = (input.closest('label')?.textContent.trim() || input.value) + ' ×';
      button.addEventListener('click', () => {
        input.checked = false;
        input.dispatchEvent(new Event('change', {bubbles:true}));
      });
      chips.append(button);
    });
    if (search?.value.trim()) {
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = 'Search ' + search.value + ' ×';
      button.addEventListener('click', () => {search.value=''; search.dispatchEvent(new Event('input',{bubbles:true}));});
      chips.append(button);
    }
  }
  form.addEventListener('change', render);
  form.addEventListener('reset', () => setTimeout(render, 0));
  search?.addEventListener('input', render);
  render();
});
document.addEventListener('DOMContentLoaded', () => {
  const carousel = document.querySelector('.hero-carousel');
  if (!carousel) return;
  const track = carousel.querySelector('.hero-carousel-track');
  const slides = [...track.children];
  const status = carousel.querySelector('[data-carousel-status]');
  const pause = carousel.querySelector('[data-carousel-pause]');
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
  let paused = reduced.matches, timer, interacting = false;
  const index = () => Math.round(track.scrollLeft / track.clientWidth);
  const move = n => track.scrollTo({left: ((n + slides.length) % slides.length) * track.clientWidth, behavior: reduced.matches ? 'auto' : 'smooth'});
  const schedule = () => { clearInterval(timer); if (!paused && !interacting && !document.hidden) timer = setInterval(() => move(index() + 1), 5000); };
  const updatePause = () => { pause.textContent = paused ? 'Play' : 'Pause'; pause.setAttribute('aria-pressed', String(paused)); schedule(); };
  carousel.querySelector('[data-carousel-prev]').addEventListener('click', () => { move(index() - 1); schedule(); });
  carousel.querySelector('[data-carousel-next]').addEventListener('click', () => { move(index() + 1); schedule(); });
  pause.addEventListener('click', () => { paused = !paused; updatePause(); });
  track.addEventListener('scroll', () => { status.textContent = `${index() + 1} / ${slides.length}`; schedule(); }, {passive: true});
  carousel.addEventListener('pointerenter', () => { interacting = true; schedule(); });
  carousel.addEventListener('pointerleave', () => { interacting = false; schedule(); });
  carousel.addEventListener('focusin', () => { interacting = true; schedule(); });
  carousel.addEventListener('focusout', event => { if (!carousel.contains(event.relatedTarget)) { interacting = false; schedule(); } });
  document.addEventListener('visibilitychange', schedule);
  updatePause();
});
