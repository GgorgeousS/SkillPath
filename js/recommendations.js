(function () {
  'use strict';

  // Временная логика рекомендаций по тегам опроса (до задачи 2.1: DirectionMatcher на backend по областям интересов).
  // Направления - коды справочника /api/directory.
  const WEIGHTS = {
    'Верстка (HTML/CSS)': { frontend: 3, uiux: 1 },
    JavaScript: { frontend: 3, backend: 1 },
    'API (HTTP/Postman)': { backend: 2, qa: 2, frontend: 1 },
    'SQL / Базы данных': { backend: 3, 'data-analyst': 3, qa: 1 },
    Python: { backend: 2, 'data-analyst': 2, devops: 1 },
    'Аналитика (Excel/BI)': { 'data-analyst': 3 },
    'Тестирование (QA)': { qa: 3 },
    'Дизайн (Figma)': { uiux: 3 },
    'UX-исследования': { uiux: 3 },
    Linux: { devops: 3, cybersecurity: 2, backend: 1 },
    Docker: { devops: 3, backend: 1 },
    'CI/CD': { devops: 3 },
    'Мобильная разработка': { mobile: 3 },
    'Сети и безопасность': { cybersecurity: 3, devops: 1 },
  };

  function computeDirections(interests) {
    const all = window.SkillPathDirections.ALL;
    const scores = {};
    all.forEach((d) => {
      scores[d] = 0;
    });

    (interests || []).forEach((interest) => {
      const map = WEIGHTS[interest];
      if (!map) return;
      Object.keys(map).forEach((direction) => {
        if (direction in scores) scores[direction] += map[direction];
      });
    });

    const sorted = all
      .map((code) => ({ code, score: scores[code] }))
      .sort((a, b) => b.score - a.score);

    // Показываем 2-3 наиболее подходящих направления, добираем до трёх по порядку справочника.
    // Подстановка без совпадений противоречит ПЛ1 А2 - исправляется в задаче 2.1.
    const result = sorted.filter((x) => x.score > 0).map((x) => x.code).slice(0, 3);
    for (let i = 0; i < all.length && result.length < 3; i += 1) {
      if (!result.includes(all[i])) result.push(all[i]);
    }
    return result;
  }

  window.SkillPathRecommend = {
    computeDirections,
  };
})();
