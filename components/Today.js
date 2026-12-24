(function () {
  'use strict';

  window.SkillPathComponents = window.SkillPathComponents || {};

  const TODAY_LIMIT = 3;
  const NEXT_LIMIT = 3;
  const TYPE_TEXT = { article: 'Статья', course: 'Курс', video: 'Видео', documentation: 'Документация' };

  function plural(n, one, few, many) {
    const m10 = n % 10;
    const m100 = n % 100;
    if (m10 === 1 && m100 !== 11) return one;
    if (m10 >= 2 && m10 <= 4 && (m100 < 12 || m100 > 14)) return few;
    return many;
  }

  // Главная для вошедшего: что изучать сегодня и прогресс по плану.
  const Today = {
    name: 'Today',
    components: {
      DailyPlan: window.SkillPathComponents.DailyPlan,
      Gauge: window.SkillPathComponents.Gauge,
      StateBlock: window.SkillPathComponents.StateBlock,
    },
    setup() {
      const time = window.SkillPathTime;
      const auth = SkillPathAuth.auth;
      const map = SkillPathStore.skillMap;
      const active = SkillPathStore.activePlan;
      const state = SkillPathStore.state;

      // Обновляем и карту навыков, и план. На главной показаны данные из обоих запросов.
      function retry() {
        SkillPathStore.loadSkillMap();
        SkillPathStore.loadActivePlan();
      }
      Vue.onMounted(retry);

      const name = Vue.computed(() => ((auth.user && auth.user.name) || '').trim());
      const plan = Vue.computed(() => active.data);
      const progress = Vue.computed(() => (plan.value ? plan.value.progress : null));
      const hasDirection = Vue.computed(() => !!state.selected_direction);
      const hasMap = Vue.computed(() => !!(map.data && map.data.assessment));
      const ready = Vue.computed(() => active.loaded && (
        !!plan.value || !hasDirection.value || map.data !== null || (!!map.error && !map.loading)
      ));
      const failed = Vue.computed(() => !plan.value && (
        active.error || (hasDirection.value && map.error?.status !== 409 ? map.error : null)
      ));

      const overdue = (s) => !s.done && s.due_date && s.due_date < time.today();
      const pending = Vue.computed(() => (plan.value ? plan.value.steps.filter((s) => !s.done) : []));
      // Сегодня: текущий шаг и просроченные, но не больше трёх.
      const todaySteps = Vue.computed(() => {
        const list = pending.value.filter((s, i) => i === 0 || overdue(s));
        return list.slice(0, TODAY_LIMIT);
      });
      const nextSteps = Vue.computed(() => pending.value.filter((s) => !todaySteps.value.includes(s)).slice(0, NEXT_LIMIT));

      const fmtDay = (iso) => (iso ? time.formatDate(iso, { day: 'numeric', month: 'long', year: 'numeric' }) : '-');
      const hoursText = (n) => n + ' ' + plural(n, 'час', 'часа', 'часов');
      const stepsLeft = Vue.computed(() => {
        const n = progress.value ? progress.value.steps_total - progress.value.steps_done : 0;
        return n + ' ' + plural(n, 'шаг', 'шага', 'шагов');
      });
      const greeting = Vue.computed(() => (name.value ? name.value + ', вот что на сегодня' : 'Что на сегодня'));
      const direction = Vue.computed(() => (plan.value ? plan.value.direction.title + ' · ' + plan.value.position.title : ''));

      const busy = Vue.ref('');
      const markError = Vue.ref('');
      async function toggle(s, ev) {
        const done = ev.target.checked;
        ev.target.checked = s.done;
        if (busy.value) return;
        busy.value = s.skill.code;
        markError.value = '';
        const res = await window.SkillPathAPI.markStep(s.skill.code, done);
        busy.value = '';
        if (res.error) {
          markError.value = res.error.message;
          return;
        }
        SkillPathStore.setActivePlan(res.data);
        SkillPathStore.loadSkillMap();
        if (done) SkillPathStore.logEvent('plan', 'Выполнен шаг плана: ' + s.skill.title);
        if (res.data.status === 'completed') {
          SkillPathStore.logEvent('plan', 'Карьерный план выполнен: позиция «' + res.data.position.title + '»');
        }
      }

      return {
        TYPE_TEXT, plan, progress, hasDirection, hasMap, ready, failed, active, todaySteps, nextSteps, greeting, direction,
        stepsLeft, busy, markError, overdue, fmtDay, hoursText, toggle, retry,
        mapReadiness: Vue.computed(() => (hasMap.value ? map.data.readiness : null)),
      };
    },
    template: `
      <main class="page" id="main">
        <div class="shell view view--narrow">
          <state-block v-if="failed" icon="circle-alert" tone="error" title="Не удалось загрузить данные" :text="failed.message">
            <button class="btn btn-primary" type="button" @click="retry">Повторить</button>
          </state-block>
          <state-block v-else-if="!ready" icon="calendar-check" title="Загружаем ваш план" text="Это займёт несколько секунд." />
          <state-block v-else-if="!hasDirection" icon="compass" title="Плана пока нет" text="Выберите направление и оцените навыки, чтобы составить план обучения.">
            <router-link class="btn btn-primary" to="/survey">Создать план</router-link>
            <router-link class="btn btn-quiet" to="/catalog">Открыть каталог</router-link>
          </state-block>
          <state-block v-else-if="!hasMap && !plan" icon="clipboard-check" title="Плана пока нет" text="Направление уже выбрано. Оцените навыки, чтобы построить план по вашим пробелам.">
            <router-link class="btn btn-primary" to="/skills">Оценить навыки</router-link>
          </state-block>
          <state-block v-else-if="!plan" icon="calendar-check" title="Плана пока нет" text="Выберите темп, и шаги по вашим пробелам встанут по срокам.">
            <router-link class="btn btn-primary" to="/plan">Построить план</router-link>
          </state-block>

          <template v-else>
            <div class="alert" role="status" v-if="active.error">
              <p><strong>Не удалось обновить план.</strong> Показана последняя загруженная версия.</p>
              <button class="btn btn-quiet" type="button" @click="retry">Повторить</button>
            </div>
            <header class="who">
              <gauge :value="mapReadiness" label="Готовность к позиции" />
              <div class="who__text">
                <h1 class="view__title">{{ greeting }}</h1>
                <p class="view__sub">{{ direction }}</p>
              </div>
              <dl class="figures">
                <div><dt>шагов выполнено</dt><dd>{{ progress.steps_done }} из {{ progress.steps_total }}</dd></div>
                <div><dt>часов осталось</dt><dd>{{ progress.hours_left }}</dd></div>
                <div><dt>цель по плану</dt><dd>{{ fmtDay(plan.daily_target_date || plan.target_date) }}</dd></div>
              </dl>
            </header>

            <p class="alert" role="status" v-if="progress.lagging">Вы отстаёте от плана на {{ progress.lag_days }} {{ progress.lag_days === 1 ? 'день' : 'дней' }}. Можно изменить темп на странице плана.</p>

            <daily-plan v-if="plan.daily_tasks && plan.status === 'active'" :plan="plan" compact />
            <state-block v-else-if="plan.status === 'completed' || !todaySteps.length" icon="circle-check" title="Все шаги выполнены" text="Оцените навыки заново, чтобы увидеть, что осталось до цели.">
              <router-link class="btn btn-primary" to="/skills">Оценить заново</router-link>
            </state-block>

            <section class="sheet" v-else aria-labelledby="today-title">
              <h2 class="sheet__title" id="today-title">Изучить сегодня</h2>
              <p class="form-error" role="alert" v-if="markError">{{ markError }}</p>
              <ol class="steps">
                <li v-for="s in todaySteps" :key="s.skill.code" class="step">
                  <span class="step__mark">
                    <input type="checkbox" class="step__check" :checked="s.done" :disabled="busy === s.skill.code" :aria-label="'Выполнен: ' + s.skill.title" @change="toggle(s, $event)" />
                  </span>
                  <div>
                    <div class="step__head">
                      <h3 class="step__title">{{ s.skill.title }}</h3>
                      <span class="step__due" :class="{ 'is-late': overdue(s) }">{{ overdue(s) ? 'срок прошёл ' : 'до ' }}{{ fmtDay(s.due_date) }}</span>
                    </div>
                    <p class="step__meta">Уровень {{ s.level }} → {{ s.target_level }} · {{ hoursText(s.labor_hours) }}</p>
                    <p class="step__result">{{ s.expected_result }}</p>
                    <ul class="today-links" v-if="s.materials && s.materials.length">
                      <li v-for="m in s.materials.slice(0, 2)" :key="m.url"><a :href="m.url" target="_blank" rel="noopener">{{ TYPE_TEXT[m.type] || m.type }}: {{ m.title }}</a></li>
                    </ul>
                  </div>
                </li>
              </ol>
            </section>

            <section class="sheet" v-if="!plan.daily_tasks && nextSteps.length" aria-labelledby="next-title">
              <h2 class="sheet__title" id="next-title">Дальше по плану</h2>
              <ol class="today-next">
                <li v-for="s in nextSteps" :key="s.skill.code"><span>{{ s.skill.title }}</span><time>до {{ fmtDay(s.due_date) }}</time></li>
              </ol>
              <router-link class="btn btn-quiet" to="/plan">Весь план, осталось {{ stepsLeft }}</router-link>
            </section>
          </template>
        </div>
      </main>
    `,
  };

  // Гость видит лендинг, вошедший - «Сегодня».
  window.SkillPathComponents.Home = {
    name: 'Home',
    components: { Today, Onboarding: window.SkillPathComponents.Onboarding },
    setup() {
      return { loggedIn: Vue.computed(() => !!SkillPathAuth.auth.user) };
    },
    template: '<today v-if="loggedIn" /><onboarding v-else />',
  };
})();
