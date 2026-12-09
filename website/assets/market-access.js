'use strict';

if (location.hash === '#business-landing' &&
    new URLSearchParams(location.search).get('membership') === '1') {
  document.querySelector('[data-business-mode="membership"]')?.click();
}
