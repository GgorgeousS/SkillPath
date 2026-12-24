(function () {
  'use strict';

  const components = window.SkillPathComponents;
  const directions = window.SkillPathDirections;
  const maxSelection = 3;

  function useDirectionChoice() {
    const router = VueRouter.useRouter();
    const saving = Vue.ref('');
    const saveError = Vue.ref('');
    const auth = window.SkillPathAuth;

    async function choose(code) {
      if (!auth.auth.user) {
        auth.setPendingDirection(code);
        router.push({ path: '/auth', query: { mode: 'register', redirect: '/skills' } });
        return;
      }
      if (saving.value) return;
      saving.value = code;
      saveError.value = '';
      try {
        const result = await auth.saveDirection(code);
        if (result.error) {
          saveError.value = 'Не удалось сохранить выбор: ' + result.error.message;
          return;
        }
        router.push('/skills');
      } finally {
        saving.value = '';
      }
    }

    return {
      choose, saving, saveError,
      target: Vue.computed(() => SkillPathStore.state.selected_direction),
      signedIn: Vue.computed(() => !!auth.auth.user),
    };
  }

  const keySkills = (direction) => direction.keySkills.map(directions.skillLabel).join(', ');

  components.Catalog = {
    name: 'Catalog',
    setup() {
      const catalog = directions.ALL.map(directions.info);
      return { catalog, keySkills, ...useDirectionChoice() };
    },
    template: `
      <main class="page" id="main">
        <div class="shell view">
          <header class="view__head">
            <h1 class="view__title">Каталог направлений</h1>
            <div class="view__actions">
              <router-link class="btn btn-quiet" to="/compare">Сравнить направления</router-link>
              <router-link v-if="signedIn" class="btn btn-quiet" to="/survey">Подобрать по интересам</router-link>
            </div>
          </header>
          <p v-if="saveError" class="form-error" role="alert">{{ saveError }}</p>
          <div class="sheet">
            <ul class="rows">
              <li v-for="direction in catalog" :key="direction.code" :id="'direction-' + direction.code" class="dir">
                <img class="dir__cover" :src="direction.cover" alt="" width="360" height="180" loading="lazy" decoding="async" />
                <div class="dir__text">
                  <h2 class="dir__title">{{ direction.title }}<small v-if="target === direction.code">Целевое</small></h2>
                  <p>{{ direction.summary }}</p>
                  <details>
                    <summary>Задачи и ключевые навыки</summary>
                    <ul v-if="direction.tasks.length"><li v-for="task in direction.tasks" :key="task">{{ task }}</li></ul>
                    <p v-if="keySkills(direction)">Ключевые навыки: {{ keySkills(direction) }}</p>
                  </details>
                </div>
                <button class="btn btn-quiet" type="button" :disabled="!!saving"
                  @click="choose(direction.code)" :aria-label="'Выбрать направление: ' + direction.title">
                  {{ saving === direction.code ? 'Сохраняем…' : 'Выбрать' }}
                </button>
              </li>
            </ul>
          </div>
        </div>
      </main>
    `,
  };

  components.Compare = {
    name: 'Compare',
    setup() {
      const route = VueRouter.useRoute();
      const router = VueRouter.useRouter();
      const catalog = directions.ALL.map(directions.info);
      const selection = Vue.ref([]);
      Vue.watch(() => route.query.direction, (value) => {
        const codes = Array.isArray(value) ? value : [value];
        selection.value = [...new Set(codes)].filter((code) => directions.ALL.includes(code)).slice(0, maxSelection);
      }, { immediate: true });

      // Храним коды выбранных направлений, чтобы карточки всегда брали данные из справочника.
      const compared = Vue.computed(() => selection.value.map(directions.info));
      const fromResult = Vue.computed(() => route.query.from === 'result');

      function toggle(code, checked) {
        if (checked && selection.value.length >= maxSelection) return;
        const codes = checked ? [...selection.value, code] : selection.value.filter((selected) => selected !== code);
        selection.value = codes;
        router.replace({ query: { ...route.query, direction: codes.length ? codes : undefined } });
      }

      return { catalog, selection, compared, maxSelection, fromResult, toggle, keySkills, ...useDirectionChoice() };
    },
    template: `
      <main class="page" id="main">
        <div class="shell view">
          <header class="view__head">
            <h1 class="view__title">Сравнение направлений</h1>
            <div class="view__actions">
              <router-link class="btn btn-quiet" to="/catalog">Каталог направлений</router-link>
              <router-link v-if="fromResult && signedIn" class="btn btn-quiet" to="/result">К результатам подбора</router-link>
            </div>
          </header>
          <fieldset class="sheet compare-picker">
            <legend>Выберите 2–3 направления</legend>
            <div class="compare-options">
              <label v-for="direction in catalog" :key="direction.code">
                <input type="checkbox" :checked="selection.includes(direction.code)"
                  :disabled="selection.length >= maxSelection && !selection.includes(direction.code)"
                  @change="toggle(direction.code, $event.target.checked)" />
                <span>{{ direction.title }}</span>
              </label>
            </div>
            <p class="dir__meta" role="status">Выбрано {{ selection.length }} из {{ maxSelection }}</p>
          </fieldset>
          <p v-if="saveError" class="form-error" role="alert">{{ saveError }}</p>
          <div v-if="compared.length >= 2" class="compare-grid">
            <article v-for="direction in compared" :key="direction.code" class="sheet compare-card">
              <img class="dir__cover" :src="direction.cover" alt="" width="360" height="180" loading="lazy" decoding="async" />
              <h2 class="dir__title">{{ direction.title }}<small v-if="target === direction.code">Целевое</small></h2>
              <p v-if="direction.summary">{{ direction.summary }}</p>
              <dl>
                <dt>Порог входа</dt><dd>{{ direction.entry }}</dd>
                <dt>Востребованность</dt><dd>{{ direction.demandText }}</dd>
                <dt>Ключевые навыки</dt><dd>{{ keySkills(direction) || 'Нет данных' }}</dd>
                <dt>Типовые задачи</dt>
                <dd>
                  <ul v-if="direction.tasks.length"><li v-for="task in direction.tasks" :key="task">{{ task }}</li></ul>
                  <span v-else>Нет данных</span>
                </dd>
              </dl>
              <button class="btn btn-quiet" type="button" :disabled="!!saving"
                @click="choose(direction.code)" :aria-label="'Выбрать направление: ' + direction.title">
                {{ saving === direction.code ? 'Сохраняем…' : 'Выбрать' }}
              </button>
            </article>
          </div>
        </div>
      </main>
    `,
  };
})();
