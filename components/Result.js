(function () {
  'use strict';

  window.SkillPathComponents = window.SkillPathComponents || {};

  window.SkillPathComponents.Result = {
    name: 'Result',
    components: { FlowSteps: window.SkillPathComponents.FlowSteps, StateBlock: window.SkillPathComponents.StateBlock },
    setup() {
      const router = VueRouter.useRouter();
      const state = SkillPathStore.state;
      const D = window.SkillPathDirections;

      // Результат подбора (ПЛ1): до трёх направлений. Пользователь сам выбирает цель.
      const directions = Vue.computed(() => (state.recommended_directions || []).filter((code) => D.ALL.includes(code)).slice(0, 3));
      const initial = state.selected_direction;
      const selected = Vue.ref(directions.value.includes(initial) ? initial : '');
      const saving = Vue.ref(false);
      const saveError = Vue.ref('');

      // Рекомендации помогают выбрать направление. Для плана ещё нужна оценка навыков.
      async function buildPlan() {
        if (!selected.value || saving.value) return;
        saving.value = true;
        saveError.value = '';
        const res = await SkillPathAuth.saveDirection(selected.value, state.survey.interests);
        saving.value = false;
        if (res.error) {
          saveError.value = 'Не удалось сохранить выбор: ' + res.error.message;
          return;
        }
        router.push('/skills');
      }

      function goCompare() {
        router.push({ path: '/compare', query: { direction: directions.value, from: 'result' } });
      }

      function changeChoice() {
        router.push('/survey');
      }

      const matchesOf = (direction) => (state.direction_matches || {})[direction] || 0;

      function infoFor(direction) {
        return D.info(direction) || { title: direction, summary: '', tasks: [], keySkills: [] };
      }

      const keySkillsOf = (direction) => infoFor(direction).keySkills.map(D.skillLabel).join(', ');

      return { directions, selected, saving, saveError, buildPlan, goCompare, changeChoice, infoFor, keySkillsOf, matchesOf };
    },
    template: `
      <main class="page" id="main">
        <div class="shell view view--narrow">
          <flow-steps :current="0" />

          <state-block v-if="!directions.length" icon="compass" title="Направления пока не подобраны">
            <button type="button" class="btn btn-primary" @click="changeChoice">Пройти опрос</button>
          </state-block>

          <template v-else>
            <header>
              <h1 class="view__title">Вам подходят</h1>
              <p class="view__sub">Выберите одно направление - по нему построим оценку навыков и план.</p>
            </header>

            <div class="sheet">
              <ul class="rows" role="radiogroup" aria-label="Рекомендованные направления">
                <li v-for="d in directions" :key="d">
                  <label class="pick">
                    <input type="radio" name="direction" :value="d" v-model="selected" />
                    <span class="pick__dot" aria-hidden="true"></span>
                    <span class="pick__body">
                      <b>{{ infoFor(d).title }}</b>
                      <span>{{ infoFor(d).summary }}</span>
                      <span>Совпадений с вашими областями: {{ matchesOf(d) }} · {{ keySkillsOf(d) }}</span>
                    </span>
                  </label>
                  <details>
                    <summary>Примеры задач</summary>
                    <ul><li v-for="t in infoFor(d).tasks" :key="t">{{ t }}</li></ul>
                  </details>
                </li>
              </ul>
            </div>

            <div v-if="saveError" class="alert" role="alert">
              <p>{{ saveError }}</p>
              <button type="button" class="btn btn-quiet" :disabled="saving" @click="buildPlan">Повторить</button>
            </div>

            <div class="view__actions">
              <button type="button" class="text-link" @click="goCompare">Сравнить направления</button>
              <router-link class="text-link" to="/catalog">Открыть каталог</router-link>
              <button type="button" class="text-link" @click="changeChoice">Изменить выбор</button>
            </div>

            <div class="bar">
              <span class="bar__info">{{ selected ? infoFor(selected).title : 'Направление не выбрано' }}</span>
              <button class="btn btn-primary" type="button" :disabled="!selected || saving" @click="buildPlan">{{ saving ? 'Сохраняем…' : 'Оценить навыки' }}</button>
            </div>
          </template>
        </div>
      </main>
    `,
  };
})();
