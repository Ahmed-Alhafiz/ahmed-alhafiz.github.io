/* Each optional illustration belongs to an existing section. The article and
   the opening miniature stay fully readable without this enhancement. */
(() => {
  'use strict';
  const reader = document.querySelector('main.reader');
  if (!reader) return;
  for (const slot of reader.querySelectorAll('template[data-before-section]')) {
    const heading = document.getElementById(slot.dataset.beforeSection);
    if (!heading || !reader.contains(heading) || !heading.matches('.prosebody h2')) continue;
    const frame = slot.content.querySelector('.illumination');
    const picture = frame?.querySelector('img');
    if (!picture || heading.previousElementSibling?.classList.contains('illumination')) continue;
    picture.addEventListener('error', () => frame.remove(), {once: true});
    heading.before(frame);
    slot.remove();
  }
})();
