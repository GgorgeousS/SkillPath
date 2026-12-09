(function () {
  'use strict';

  window.SkillPathComponents = window.SkillPathComponents || {};

  const LEVELS = [
    { value: 'yes', label: 'Отлично знаю' },
    { value: 'mid', label: 'Имею уверенную базу' },
    { value: 'no', label: 'Не знаю' },
  ];

  window.SkillPathComponents.Skills = {
    name: 'Skills',
    setup() {
      const state = SkillPathStore.state;
      const router = VueRouter.useRouter();

      const D = window.SkillPathDirections;
      const selectedDirection = Vue.computed(() => SkillPathStore.currentDirection());
      const primaryDirectionTitle = Vue.computed(() => D.title(selectedDirection.value));
      const skillsHeroSrc = Vue.computed(() => D.info(selectedDirection.value).cover);
      const skillsForDirection = Vue.computed(() => D.skillsOf(selectedDirection.value));
      Vue.watch(skillsForDirection, (list) => SkillPathStore.ensureSkills(list.map((s) => s.key)), { immediate: true });
      const recommendedTitles = Vue.computed(() => (state.recommended_directions || []).map(D.title).join(', '));
      const interestTitles = Vue.computed(() =>
        D.AREAS.filter((a) => (state.survey.interests || []).includes(a.id)).map((a) => a.title).join(', ')
      );

      function next() {
        const list = skillsForDirection.value;
        const known = list.filter((s) => state.skills[s.key] !== 'no').length;
        SkillPathStore.logEvent(
          'skills',
          'Оценка навыков (' + primaryDirectionTitle.value + '): знакомо ' + known + ' из ' + list.length
        );
        router.push('/roadmap');
      }

      return {
        state,
        skillsForDirection,
        LEVELS,
        next,
        primaryDirectionTitle,
        skillsHeroSrc,
        recommendedTitles,
        interestTitles,
      };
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
            <p class="subtitle">Оценка навыков</p>

            <div class="content compact">
              <div class="hint" role="note">
                <strong>Шаг 2 из 4.</strong> Честно оцените каждый навык: от этого зависят roadmap и план.
              </div>
              <div class="split">
                <div class="panel">
                  <img class="media-img media-img--tall" :src="skillsHeroSrc" alt="" aria-hidden="true" />
                  <div style="margin-top:12px;">
                    <div class="h2">{{ primaryDirectionTitle }}</div>
                    <p class="small">Список навыков</p>
                  </div>

                  <div class="list skill-list" role="group" aria-label="Навыки">
                    <div v-for="s in skillsForDirection" :key="s.key" class="list-item">
                      <span class="title">{{ s.label }}</span>
                      <span class="levels" role="radiogroup" :aria-label="'Уровень: ' + s.label">
                        <label v-for="l in LEVELS" :key="s.key + '-' + l.value" class="level">
                          <input
                            type="radio"
                            :name="'skill-' + s.key"
                            :value="l.value"
                            v-model="state.skills[s.key]"
                          />
                          <span class="level-label">{{ l.label }}</span>
                        </label>
                      </span>
                    </div>
                  </div>
                </div>

                <div class="panel">
                  <div class="h2">Ваш выбор</div>
                  <div class="note" style="margin-top:8px">
                    <div><strong>Направление:</strong> {{ primaryDirectionTitle }}</div>
                    <div style="margin-top:6px"><strong>Интересы:</strong> {{ interestTitles || '-' }}</div>
                    <div style="margin-top:6px"><strong>Рекомендации:</strong> {{ recommendedTitles || '-' }}</div>
                  </div>
                  <p class="small" style="margin-top:12px">
                    Ответы сохраняются в вашем личном кабинете автоматически. На следующем шаге вы увидите roadmap с темами.
                  </p>
                </div>
              </div>
            </div>

            <div class="sticky-footer">
              <button class="btn btn-primary" type="button" @click="next">Далее</button>
            </div>
          </div>
        </div>
      </main>
    `,
  };
})();
