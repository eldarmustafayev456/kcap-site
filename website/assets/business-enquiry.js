'use strict';
(() => {
  const form = document.querySelector('form[data-intake="business_landing"]');
  if (!form) return;
  const message = form.elements.namedItem('message');
  if (!message) return;
  const prefix = {en: 'Service', ru: 'Услуга', ko: '문의 서비스'}[form.dataset.language] || 'Service';
  let previousHeading = '';
  for (const link of document.querySelectorAll('[data-enquire-service]')) {
    link.addEventListener('click', () => {
      const heading = `${prefix}: ${link.dataset.enquireService}`;
      let text = message.value;
      // Replace only the generated service line; retain everything the visitor wrote.
      if (previousHeading && text.startsWith(previousHeading + '\n\n')) {
        text = text.slice(previousHeading.length + 2);
      } else if (previousHeading && text === previousHeading) {
        text = '';
      }
      message.value = `${heading}\n\n${text}`;
      previousHeading = heading;
      message.dispatchEvent(new Event('input', {bubbles: true}));
      // The native anchor opens the existing enquiry section, respecting reduced motion.
    });
  }
})();
