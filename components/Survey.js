(function () {
  'use strict';

  window.SkillPathComponents = window.SkillPathComponents || {};

  const MIN_AREAS = 3;

  // ПЛ1: выбор областей интересов и подбор направлений (DirectionMatcher на backend).
  window.SkillPathComponents.Survey = {
    name: 'Survey',
    components: { FlowSteps: window.SkillPathComponents.FlowSteps },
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
        window.SkillPathAuth.saveInterestDraft(Array.from(set));
        error.value = '';
        noMatches.value = false;
      }

      // Серверу нужны ID интересов. Названия пользователь видит только в форме.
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
        <div class="shell view">
          <flow-steps :current="0" />
          <header>
            <h1 class="view__title">Что вам интересно?</h1>
            <p class="view__sub">Отметьте не меньше трёх областей - подберём 2-3 направления с наибольшим числом совпадений.</p>
          </header>

          <div class="areas" role="group" aria-label="Области интересов">
            <label v-for="a in areas" :key="a.id" class="area" :class="{ 'is-selected': selected.includes(a.id) }">
              <input type="checkbox" :checked="selected.includes(a.id)" @change="toggle(a.id)" />
              <b>{{ a.title }}</b>
              <span>{{ a.description }}</span>
            </label>
          </div>

          <p v-if="error" class="form-error" role="alert">{{ error }}</p>
          <div v-if="noMatches" class="alert" role="alert">
            <p><strong>Подходящих направлений не нашлось.</strong> Измените выбор областей или посмотрите все направления.</p>
            <div class="view__actions">
              <button type="button" class="btn btn-quiet" @click="noMatches = false">Изменить выбор</button>
              <router-link class="btn btn-quiet" to="/catalog">Открыть каталог</router-link>
            </div>
          </div>

          <div class="bar">
            <span class="bar__info" aria-live="polite">Выбрано: {{ selected.length }}<template v-if="selected.length < MIN_AREAS"> из {{ MIN_AREAS }}</template></span>
            <button class="btn btn-primary" type="button" :disabled="loading" @click="match">{{ loading ? 'Подбираем…' : 'Подобрать направления' }}</button>
          </div>
        </div>
      </main>
    `,
  };
})();
