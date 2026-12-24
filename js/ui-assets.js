(function () {
  'use strict';

  // Оформление по кодам справочника: обложки направлений. Данные справочника - в /api/directory.

  const COVERS = {
    frontend: './assets/directions/frontend.webp',
    backend: './assets/directions/backend.webp',
    qa: './assets/directions/qa.webp',
    uiux: './assets/directions/uiux.webp',
    'data-analyst': './assets/directions/data-analyst.webp',
    devops: './assets/directions/devops.webp',
    mobile: './assets/directions/mobile.webp',
    cybersecurity: './assets/directions/cybersecurity.webp',
  };
  const DEFAULT_COVER = './assets/cover-ux.svg';

  window.SkillPathUI = {
    coverOf: (code) => COVERS[code] || DEFAULT_COVER,
  };
})();
