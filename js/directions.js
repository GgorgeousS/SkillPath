(function () {
  'use strict';

  // Справочник направлений и навыков из GET /api/directory. Копия хранится в localStorage:
  // при запуске сразу берётся она, а свежие данные загружаются в фоне (API на Render может «просыпаться»).
  const LS_KEY = 'skillpath_directory_v3';
  const LEVEL_TEXT = { 1: 'Низкий', 2: 'Средний', 3: 'Высокий' };

  // Названия направлений, которые хранились в данных пользователя до перехода на коды (задача 1.3).
  // Удаляется вместе с user_state в задаче 4.5.
  const LEGACY_CODES = {
    Frontend: 'frontend',
    Backend: 'backend',
    'QA Manual': 'qa',
    'UI/UX': 'uiux',
    'Data Analyst': 'data-analyst',
    DevOps: 'devops',
    Mobile: 'mobile',
    Cybersecurity: 'cybersecurity',
  };

  const DIRECTION_INFO = {};
  const SKILL_INFO = {};
  const ALL = [];
  const MATERIALS = {};
  const AREAS = [];

  function apply(data) {
    const UI = window.SkillPathUI;
    [DIRECTION_INFO, SKILL_INFO, MATERIALS].forEach((o) => Object.keys(o).forEach((k) => delete o[k]));
    ALL.length = 0;
    AREAS.length = 0;

    (data.materials || []).forEach((m) => {
      MATERIALS[m.id] = m;
    });
    Object.keys(data.skills || {}).forEach((code) => {
      const s = data.skills[code];
      SKILL_INFO[code] = {
        key: code,
        label: s.title,
        desc: s.description,
        section: s.section,
        weight: s.weight,
        hoursPerLevel: s.hours_per_level,
        materials: (s.materials || []).map((id) => MATERIALS[id]).filter(Boolean),
      };
    });
    (data.directions || []).forEach((d) => {
      ALL.push(d.code);
      const junior = (d.positions || []).find((p) => p.code === 'junior');
      const req = junior ? junior.requirements : {};
      DIRECTION_INFO[d.code] = {
        code: d.code,
        title: d.title,
        summary: d.description,
        tasks: d.typical_tasks || [],
        cover: UI.coverOf(d.code),
        skills: d.skills || [],
        // Ключевые навыки (ПЛ2, ГС3) - обязательные для позиции «Джун».
        keySkills: (d.skills || []).filter((s) => req[s] && req[s].mandatory),
        prerequisites: d.prerequisites || [],
        positions: d.positions || [],
        entryThreshold: d.entry_threshold,
        entry: LEVEL_TEXT[d.entry_threshold] || '',
        demand: d.demand,
        demandText: LEVEL_TEXT[d.demand] || '',
        version: d.version,
        interestAreas: d.interest_areas || [],
      };
    });
    (data.interest_areas || []).forEach((a) => AREAS.push(a));
  }

  function readCache() {
    try {
      const raw = localStorage.getItem(LS_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch (_) {
      return null;
    }
  }

  function writeCache(data) {
    try {
      localStorage.setItem(LS_KEY, JSON.stringify(data));
    } catch (_) {
      /* хранилище недоступно - работаем без копии */
    }
  }

  // Перед показом сохранённой копии проверяем, что в ней есть нужные поля справочника.
  function isValid(data) {
    return !!(data && Array.isArray(data.directions) && data.directions.length && data.skills);
  }

  async function fetchFresh() {
    const res = await window.SkillPathAPI.getDirectory();
    if (res.error || !isValid(res.data)) {
      throw new Error(res.error ? res.error.message : 'Справочник пуст');
    }
    writeCache(res.data);
    return res.data;
  }

  // При открытии берём опубликованные данные; сохранённая копия помогает при недоступном API.
  async function load() {
    const cached = readCache();
    if (isValid(cached)) {
      try {
        apply(await fetchFresh());
        return { fromCache: false };
      } catch (_) {
        apply(cached);
        return { fromCache: true };
      }
    }
    apply(await fetchFresh());
    return { fromCache: false };
  }

  function normalizeCode(value) {
    const v = String(value || '');
    return LEGACY_CODES[v] || v;
  }

  function info(code) {
    return DIRECTION_INFO[code] || null;
  }

  function title(code) {
    const i = info(code);
    return i ? i.title : String(code || '');
  }

  function skillLabel(code) {
    return SKILL_INFO[code] ? SKILL_INFO[code].label : String(code || '');
  }

  function skillsOf(code) {
    const i = info(code);
    return i ? i.skills.map((k) => ({ key: k, label: skillLabel(k) })) : [];
  }

  // Материалы навыков направления без повторов.
  function materialsOf(code) {
    const i = info(code);
    if (!i) return [];
    const seen = new Set();
    const out = [];
    i.skills.forEach((k) => {
      (SKILL_INFO[k] ? SKILL_INFO[k].materials : []).forEach((m) => {
        if (!seen.has(m.id)) {
          seen.add(m.id);
          out.push(m);
        }
      });
    });
    return out;
  }

  window.SkillPathDirections = {
    DIRECTION_INFO,
    SKILL_INFO,
    ALL,
    AREAS,
    load,
    normalizeCode,
    info,
    title,
    skillLabel,
    skillsOf,
    materialsOf,
    defaultCode: () => ALL[0] || '',
  };
})();
