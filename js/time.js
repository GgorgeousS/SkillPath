// Даты для пользователя - в поясе сервиса (backend: TIME_ZONE в config.py).
(function () {
  const TIME_ZONE = 'Asia/Krasnoyarsk';

  // 'YYYY-MM-DD' - календарная дата без времени, остальное - момент времени (UTC из API)
  function toDate(value) {
    if (typeof value === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(value)) {
      return { d: new Date(value + 'T00:00:00Z'), tz: 'UTC' };
    }
    return { d: new Date(value), tz: TIME_ZONE };
  }
  function formatDate(value, opts) {
    if (!value) return '';
    const t = toDate(value);
    return t.d.toLocaleDateString('ru-RU', { ...(opts || { dateStyle: 'medium' }), timeZone: t.tz });
  }
  function formatDateTime(value, opts) {
    if (!value) return '';
    const t = toDate(value);
    return t.d.toLocaleString('ru-RU', { ...(opts || { dateStyle: 'short', timeStyle: 'short' }), timeZone: t.tz });
  }

  // Сегодняшняя дата в поясе сервиса, 'YYYY-MM-DD' - для сравнения со сроками шагов.
  function today() {
    return new Date().toLocaleDateString('en-CA', { timeZone: TIME_ZONE });
  }

  window.SkillPathTime = { TIME_ZONE, formatDate, formatDateTime, today };
})();
