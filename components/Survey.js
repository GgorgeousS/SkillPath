(function () {
  'use strict';

  window.SkillPathComponents = window.SkillPathComponents || {};

  const MIN_AREAS = 3;

  // ПЛ1: выбор областей интересов и подбор направлений (DirectionMatcher на backend).
  window.SkillPathComponents.Survey = {
    name: 'Survey',
    setup() {
      const router = VueRouter.useRouter();
      const state = SkillPathStore.state;
      const D = window.SkillPathDirections;

      const areas = Vue.computed(() => D.AREAS);
      const selected = Vue.computed(() => state.survey.interests);
      const loading = Vue.ref(false);
      const error = Vue.ref('');
      const noMatches = Vue.ref(false);

      function toggle(id) {
        const set = new Set(state.survey.interests);
        if (set.has(id)) set.delete(id);
        else set.add(id);
        state.survey.interests = Array.from(set);
        error.value = '';
        noMatches.value = false;
      }

      async function match() {
        error.value = '';
        noMatches.value = false;
        if (selected.value.length < MIN_AREAS) {
          error.value = 'Выберите не менее трёх областей';
          return;
        }
        loading.value = true;
        const res = await window.SkillPathAPI.matchDirections(selected.value);
        loading.value = false;
        if (res.error) {
          error.value = res.error.message;
          return;
        }
        const found = res.data.directions || [];
        if (!found.length) {
          noMatches.value = true;
          return;
        }
        state.recommended_directions = found.map((d) => d.code);
        state.direction_matches = Object.fromEntries(found.map((d) => [d.code, d.matches]));
        SkillPathStore.logEvent('survey', 'Подобраны направления по областям интересов (выбрано: ' + selected.value.length + ')');
        router.push('/result');
      }

      return { MIN_AREAS, areas, selected, toggle, match, loading, error, noMatches };
    },
    template: `
      <main class="page" id="main">
        <div class="shell">
          <div class="phone">
            <div class="topbar">
              <button class="back" type="button" @click="$router.back()" aria-label="Назад">←</button>
              <div class="topbar-title">SkillPath</div>
              <div class="topbar-right" aria-hidden="true">
                <img class="logo-mini" src="./assets/logo-mark.png" alt="" />
              </div>
            </div>
            <p class="subtitle">Выбор направления - отметьте интересные вам области IT</p>

            <div class="content compact">
              <div class="hint" role="note">
                <strong>Шаг 1 из 4.</strong> Отметьте не меньше трёх областей. По ним подберём 2-3 направления с наибольшим числом совпадений.
              </div>

              <div class="grid cols-3" role="group" aria-label="Области интересов">
                <label
                  v-for="a in areas"
                  :key="a.id"
                  class="direction area-card"
                  :class="{ 'is-selected': selected.includes(a.id) }"
                >
                  <div class="direction-head">
                    <span class="h2">{{ a.title }}</span>
                    <input type="checkbox" :checked="selected.includes(a.id)" @change="toggle(a.id)" />
                  </div>
                  <p class="small">{{ a.description }}</p>
                </label>
              </div>

              <p class="small" aria-live="polite" style="margin-top:12px">
                Выбрано: {{ selected.length }}<span v-if="selected.length < MIN_AREAS">, нужно не меньше {{ MIN_AREAS }}</span>
              </p>

              <div v-if="error" class="note error" role="alert">{{ error }}</div>

              <div v-if="noMatches" class="note" role="alert">
                <div><strong>Подходящих направлений не нашлось.</strong> Измените выбор областей или посмотрите все направления.</div>
                <div class="actions" style="margin-top:10px">
                  <button type="button" class="btn-ghost" @click="noMatches = false">Изменить выбор</button>
                  <router-link class="btn-ghost" to="/compare">Открыть каталог</router-link>
                </div>
              </div>
            </div>

            <div class="sticky-footer">
              <button class="btn btn-primary" :disabled="loading" @click="match">
                {{ loading ? 'Подбираем…' : 'Подобрать направления' }}
              </button>
            </div>
          </div>
        </div>
      </main>
    `,
  };
})();
