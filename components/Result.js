(function () {
  'use strict';

  window.SkillPathComponents = window.SkillPathComponents || {};

  window.SkillPathComponents.Result = {
    name: 'Result',
    setup() {
      const router = VueRouter.useRouter();
      const state = SkillPathStore.state;
      const D = window.SkillPathDirections;

      // Результат подбора (ПЛ1): 2-3 направления; целевое пользователь выбирает сам.
      const directions = Vue.computed(() => (state.recommended_directions || []).slice(0, 3));
      const initial = state.selected_direction;
      const selected = Vue.ref(directions.value.includes(initial) ? initial : '');
      const saving = Vue.ref(false);
      const saveError = Vue.ref('');

      const openDetails = Vue.ref('');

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
        router.push('/compare');
      }

      function changeChoice() {
        router.push('/survey');
      }

      const matchesOf = (direction) => (state.direction_matches || {})[direction] || 0;

      function toggleDetails(direction) {
        openDetails.value = openDetails.value === direction ? '' : direction;
      }

      function infoFor(direction) {
        return D.info(direction) || { title: direction, cover: window.SkillPathUI.coverOf(''), summary: '', tasks: [], keySkills: [] };
      }

      const keySkillsOf = (direction) => infoFor(direction).keySkills.map(D.skillLabel).join(', ');

      return { directions, selected, saving, saveError, openDetails, buildPlan, goCompare, changeChoice, toggleDetails, infoFor, keySkillsOf, matchesOf };
    },
    template: `
      <main class="page" id="main">
        <div class="shell">
          <div class="phone">
            <div class="topbar">
              <button class="back" type="button" @click="$router.back()" aria-label="Назад">←</button>
              <div class="topbar-title">SkillPath</div>
              <div class="topbar-right" aria-hidden="true">
                <img
                  class="logo-mini"
                  src="./assets/logo-mark.png"
                  alt=""
                />
              </div>
            </div>
            <p class="subtitle">Направления по выбранным областям интересов</p>

            <div class="content compact">
              <div class="hint" role="note">
                <strong>Шаг 1 из 4.</strong> Выберите одно направление целевым - по нему построим оценку навыков и план. Если сомневаетесь, сравните направления.
              </div>

              <div class="grid cols-3" v-if="directions.length" role="radiogroup" aria-label="Рекомендованные направления">
                <div class="direction" :class="{ 'is-selected': selected === d }" v-for="(d, idx) in directions" :key="d">
                  <div class="direction-head">
                    <span class="tag" v-if="idx === 0">Рекомендуем</span>
                    <span v-else class="tag">Вариант</span>
                    <input
                      type="radio"
                      name="direction"
                      :value="d"
                      v-model="selected"
                      :aria-label="'Выбрать направление: ' + infoFor(d).title"
                    />
                  </div>
                  <img class="media-img" :src="infoFor(d).cover" alt="" aria-hidden="true" />
                  <div class="direction-body">
                    <div style="min-width:0;">
                      <div class="h2">{{ infoFor(d).title }}</div>
                      <p class="small">Совпадений с вашими областями: {{ matchesOf(d) }}</p>
                      <p class="small">{{ infoFor(d).summary }}</p>
                    </div>
                  </div>

                  <div class="actions" style="margin-top:10px">
                    <button
                      type="button"
                      class="btn-ghost"
                      :aria-expanded="openDetails === d ? 'true' : 'false'"
                      @click="toggleDetails(d)"
                    >
                      {{ openDetails === d ? 'Свернуть' : 'Примеры задач и ключевые навыки' }}
                    </button>
                  </div>

                  <div v-if="openDetails === d" class="note">
                    <div><strong>Примеры задач:</strong></div>
                    <ul class="plain-list">
                      <li v-for="t in infoFor(d).tasks" :key="t">{{ t }}</li>
                    </ul>
                    <div><strong>Ключевые навыки:</strong> {{ keySkillsOf(d) }}</div>
                  </div>
                </div>
              </div>

              <div class="note" v-else>
                Направления пока не подобраны. Отметьте области интересов и нажмите «Подобрать направления».
              </div>

              <div v-if="saveError" class="note error" role="alert">
                <div>{{ saveError }}</div>
                <div class="actions" style="margin-top:10px">
                  <button type="button" class="btn-ghost" :disabled="saving" @click="buildPlan">Повторить</button>
                </div>
              </div>

              <div class="actions" style="justify-content:center">
                <button type="button" class="btn-ghost" @click="goCompare">Сравнить направления</button>
                <button type="button" class="btn-ghost" @click="changeChoice">Изменить выбор</button>
              </div>
            </div>

            <div class="sticky-footer">
              <button class="btn btn-primary" :disabled="!selected || saving" @click="buildPlan">
                {{ saving ? 'Сохраняем…' : 'Оценить навыки' }}
              </button>
            </div>
          </div>
        </div>
      </main>
    `,
  };
})();
