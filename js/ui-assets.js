(function () {
  'use strict';

  // Оформление по кодам справочника: обложки направлений. Данные справочника - в /api/directory.

  const COVERS = {
    frontend: './assets/cover-frontend.svg',
    backend: './assets/cover-frontend.svg',
    qa: './assets/cover-qa.svg',
    devops: './assets/cover-qa.svg',
    cybersecurity: './assets/cover-qa.svg',
  };
  const DEFAULT_COVER = './assets/cover-ux.svg';

  window.SkillPathUI = {
    coverOf: (code) => COVERS[code] || DEFAULT_COVER,
  };
})();
