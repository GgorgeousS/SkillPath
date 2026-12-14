(function () {
  'use strict';

  window.SkillPathComponents = window.SkillPathComponents || {};

  window.SkillPathComponents.Compare = {
    name: 'Compare',
    setup() {
      const router = VueRouter.useRouter();
      const state = SkillPathStore.state;
      const D = window.SkillPathDirections;

      const rows = Vue.computed(() => {
        const recommended = (state.recommended_directions || []).slice(0, 3);
        // Рекомендованные направления поднимаем наверх, остальные - в исходном порядке.
        const order = recommended.concat(D.ALL.filter((d) => !recommended.includes(d)));
        return order.map((key) => {
          const i = D.info(key);
          return {
            key,
            recommended: recommended.includes(key),
            selected: state.selected_direction === key,
            title: i.title,
            summary: i.summary,
            tasks: i.tasks,
            skills: i.keySkills.map(D.skillLabel),
            entry: i.entry,
            demand: i.demandText,
          };
        });
      });

      const saving = Vue.ref('');
      const saveError = Vue.ref('');

      async function choose(key) {
        // Без аккаунта выбор запоминаем, регистрируем пользователя и после входа продолжаем с этого места.
        if (!SkillPathAuth.auth.user) {
          SkillPathAuth.setPendingDirection(key);
          router.push({ path: '/auth', query: { mode: 'register', redirect: '/skills' } });
          return;
        }
        if (saving.value) return;
        saving.value = key;
        saveError.value = '';
        const res = await SkillPathAuth.saveDirection(key);
        saving.value = '';
        if (res.error) {
          saveError.value = 'Не удалось сохранить выбор: ' + res.error.message;
          return;
        }
        router.push('/skills');
      }

      return { rows, choose, saving, saveError };
    },
    template: `
      <main class="page" id="main">
        <div class="shell view">
          <header>
            <h1 class="view__title">Направления</h1>
            <p class="view__sub">Чем занимается специалист, порог входа и спрос. Подобранные по вашим интересам стоят выше.</p>
          </header>

          <p v-if="saveError" class="form-error" role="alert">{{ saveError }}</p>

          <div class="sheet">
            <ul class="rows">
              <li v-for="r in rows" :key="r.key" class="dir">
                <div class="dir__text">
                  <h2 class="dir__title">{{ r.title }}<small v-if="r.selected">выбрано</small><small v-else-if="r.recommended">подходит вам</small></h2>
                  <p>{{ r.summary }}</p>
                  <p class="dir__meta">Порог входа: {{ r.entry }} · Спрос: {{ r.demand }}</p>
                  <details>
                    <summary>Задачи и навыки</summary>
                    <ul><li v-for="t in r.tasks" :key="t">{{ t }}</li></ul>
                    <p>Навыки: {{ r.skills.join(', ') }}</p>
                  </details>
                </div>
                <button class="btn btn-quiet" type="button" :disabled="!!saving" @click="choose(r.key)" :aria-label="'Выбрать направление: ' + r.title">{{ saving === r.key ? 'Сохраняем…' : 'Выбрать' }}</button>
              </li>
            </ul>
          </div>
        </div>
      </main>
    `,
  };
})();
