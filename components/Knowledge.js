(function () {
  'use strict';

  const TYPES = { article: 'Статья', course: 'Курс', video: 'Видео', documentation: 'Документация' };
  const LEVELS = { 1: 'Начальная', 2: 'Средняя', 3: 'Высокая' };
  const FILTER_KEYS = ['q', 'direction', 'skill', 'type', 'difficulty'];

  window.SkillPathComponents.Knowledge = {
    name: 'Knowledge',
    components: { StateBlock: window.SkillPathComponents.StateBlock },
    setup() {
      const directory = window.SkillPathDirections;
      const api = window.SkillPathAPI;
      const auth = window.SkillPathAuth.auth;
      const route = VueRouter.useRoute();
      const router = VueRouter.useRouter();
      const filters = Vue.reactive({ q: '', direction: '', skill: '', type: '', difficulty: '' });
      const directions = directory.ALL.map((code) => directory.info(code));
      const skills = Vue.computed(() => {
        const selected = directions.filter((d) => !filters.direction || d.code === filters.direction);
        const codes = new Set(selected.flatMap((d) => d.skills));
        return [...codes].map((code) => directory.SKILL_INFO[code]).filter(Boolean)
          .sort((a, b) => a.label.localeCompare(b.label, 'ru'));
      });

      Vue.watch(() => route.query, (query) => {
        for (const key of FILTER_KEYS) filters[key] = typeof query[key] === 'string' ? query[key] : '';
        if (!directions.some((d) => d.code === filters.direction)) filters.direction = '';
        if (!skills.value.some((s) => s.key === filters.skill)) filters.skill = '';
        if (!Object.hasOwn(TYPES, filters.type)) filters.type = '';
        if (!Object.hasOwn(LEVELS, filters.difficulty)) filters.difficulty = '';
      }, { immediate: true });

      function changeDirection() {
        if (!skills.value.some((skill) => skill.key === filters.skill)) filters.skill = '';
      }

      const saved = Vue.ref(new Set());
      const saving = Vue.reactive(new Set());
      const onlyFavorites = Vue.ref(false);
      const favoritesReady = Vue.ref(false);
      const loadError = Vue.ref('');
      const actionError = Vue.ref('');
      let favoritesRequest = 0;
      async function loadFavorites() {
        const request = ++favoritesRequest;
        saved.value = new Set();
        saving.clear();
        favoritesReady.value = false;
        loadError.value = actionError.value = '';
        if (!auth.user) return;
        const res = await api.favorites();
        if (request !== favoritesRequest) return;
        if (res.error) {
          loadError.value = res.error.message;
          return;
        }
        saved.value = new Set(res.data.material_ids);
        favoritesReady.value = true;
      }
      Vue.watch(() => auth.user?.id, () => {
        onlyFavorites.value = false;
        loadFavorites();
      }, { immediate: true });

      // Избранное привязано к аккаунту по ID материала. Название и ссылка могут измениться.
      async function toggleFavorite(id) {
        if (!favoritesReady.value || saving.has(id)) return;
        const request = favoritesRequest;
        const adding = !saved.value.has(id);
        actionError.value = '';
        saving.add(id);
        const res = await api.setFavorite(id, adding);
        if (request !== favoritesRequest) return;
        saving.delete(id);
        if (res.error) {
          actionError.value = res.error.message;
          return;
        }
        if (adding) saved.value.add(id);
        else saved.value.delete(id);
      }

      const items = Vue.computed(() => {
        const q = filters.q.trim().toLowerCase();
        const found = new Map();
        for (const direction of directions) {
          if (filters.direction && filters.direction !== direction.code) continue;
          for (const code of direction.skills) {
            if (filters.skill && filters.skill !== code) continue;
            const skill = directory.SKILL_INFO[code];
            if (!skill) continue;
            for (const material of skill.materials) {
              if (filters.type && filters.type !== material.type) continue;
              if (filters.difficulty && Number(filters.difficulty) !== material.difficulty) continue;
              if (onlyFavorites.value && !saved.value.has(material.id)) continue;
              const text = [material.title, skill.label, direction.title].join(' ').toLowerCase();
              if (q && !text.includes(q)) continue;
              if (!found.has(material.id)) found.set(material.id, { ...material, skills: new Set() });
              found.get(material.id).skills.add(skill.label);
            }
          }
        }
        return [...found.values()].sort((a, b) => a.title.localeCompare(b.title, 'ru'));
      });

      function reset() {
        for (const key of FILTER_KEYS) filters[key] = '';
        if (Object.keys(route.query).length) router.replace({ path: route.path });
      }

      return {
        TYPES, LEVELS, filters, directory, directions, skills, items, reset, changeDirection, auth,
        saved, saving, onlyFavorites, favoritesReady, loadError, actionError, loadFavorites, toggleFavorite,
      };
    },
    template: `
      <main class="page" id="main">
        <div class="shell view view--narrow">
          <header><h1 class="view__title">База знаний</h1></header>
          <div class="field kb-search">
            <label class="label" for="kb-search">Поиск материалов</label>
            <input id="kb-search" class="input" type="search" v-model="filters.q" placeholder="Например: SQL, Figma, Docker" />
          </div>
          <div class="form-grid">
            <div class="field">
              <label class="label" for="kb-direction">Направление</label>
              <select id="kb-direction" class="select" v-model="filters.direction" @change="changeDirection">
                <option value="">Все направления</option>
                <option v-for="d in directions" :key="d.code" :value="d.code">{{ d.title }}</option>
              </select>
            </div>
            <div class="field">
              <label class="label" for="kb-skill">Навык</label>
              <select id="kb-skill" class="select" v-model="filters.skill">
                <option value="">Все навыки</option>
                <option v-for="s in skills" :key="s.key" :value="s.key">{{ s.label }}</option>
              </select>
            </div>
            <div class="field">
              <label class="label" for="kb-type">Тип</label>
              <select id="kb-type" class="select" v-model="filters.type">
                <option value="">Все типы</option>
                <option v-for="(label, code) in TYPES" :key="code" :value="code">{{ label }}</option>
              </select>
            </div>
            <div class="field">
              <label class="label" for="kb-level">Сложность</label>
              <select id="kb-level" class="select" v-model="filters.difficulty">
                <option value="">Любая сложность</option>
                <option v-for="(label, code) in LEVELS" :key="code" :value="code">{{ label }}</option>
              </select>
            </div>
          </div>
          <div class="view__actions">
            <button type="button" class="btn btn-quiet" @click="reset">Сбросить фильтры</button>
            <button v-if="auth.user" type="button" class="btn btn-quiet" :aria-pressed="onlyFavorites"
              :disabled="!favoritesReady" @click="onlyFavorites = !onlyFavorites">Только избранное</button>
          </div>
          <p v-if="loadError" role="alert">Не удалось загрузить избранное. {{ loadError }}
            <button class="link-btn" type="button" @click="loadFavorites">Повторить</button>
          </p>
          <p v-if="actionError" role="alert">{{ actionError }}</p>
          <p aria-live="polite">Материалов: {{ items.length }}</p>
          <div class="sheet" v-if="items.length">
            <ul class="rows">
              <li v-for="item in items" :key="item.id">
                <div class="kb">
                  <a :href="item.url" target="_blank" rel="noopener noreferrer">{{ item.title }}</a>
                  <p>{{ TYPES[item.type] }} · {{ LEVELS[item.difficulty] }}<template v-if="item.language"> · {{ item.language }}</template><template v-if="item.duration_minutes"> · {{ item.duration_minutes }} мин</template></p>
                  <p class="small">{{ [...item.skills].join(', ') }}</p>
                  <button v-if="auth.user" class="btn btn-quiet" type="button" :aria-pressed="saved.has(item.id)"
                    :disabled="!favoritesReady || saving.has(item.id)" @click="toggleFavorite(item.id)">
                    {{ saved.has(item.id) ? 'Убрать из избранного' : 'В избранное' }}
                  </button>
                </div>
              </li>
            </ul>
          </div>
          <state-block v-else icon="search" title="Материалы не найдены"
            :text="onlyFavorites ? 'Добавьте материалы в избранное или измените фильтры.' : 'Измените запрос или фильтры.'" />
          <details class="sheet kb">
            <summary>О направлениях</summary>
            <ul class="rows">
              <li v-for="direction in directions" :key="direction.code">
                <details class="kb">
                  <summary>{{ direction.title }}</summary>
                  <p>{{ direction.summary }}</p>
                  <h2>Навыки</h2>
                  <dl>
                    <template v-for="code in direction.skills" :key="code">
                      <template v-if="directory.SKILL_INFO[code]">
                        <dt>{{ directory.SKILL_INFO[code].label }}</dt>
                        <dd>{{ directory.SKILL_INFO[code].desc }}</dd>
                      </template>
                    </template>
                  </dl>
                  <h2>Примеры задач</h2>
                  <ul><li v-for="task in direction.tasks" :key="task">{{ task }}</li></ul>
                </details>
              </li>
            </ul>
          </details>
        </div>
      </main>
    `,
  };
})();
