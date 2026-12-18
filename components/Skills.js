(function () {
  'use strict';

  window.SkillPathComponents = window.SkillPathComponents || {};

  // Уровни навыка по ПЛ3 (общие для всех навыков).
  const LEVELS = [
    { value: 0, label: '0', text: 'Не знаком' },
    { value: 1, label: '1', text: 'Базовые знания' },
    { value: 2, label: '2', text: 'Применяю на практике' },
    { value: 3, label: '3', text: 'Уверенно владею' },
  ];

  // ПЛ3: чек-лист по разделам с автосохранением ответов (SAVE_ANSWER), завершение по F3; А1 - А4.
  window.SkillPathComponents.Skills = {
    name: 'Skills',
    components: { FlowSteps: window.SkillPathComponents.FlowSteps, StateBlock: window.SkillPathComponents.StateBlock },
    setup() {
      const router = VueRouter.useRouter();
      const D = window.SkillPathDirections;

      const loading = Vue.ref(true);
      const loadError = Vue.ref('');
      const noDirection = Vue.ref(false);
      const direction = Vue.ref('');
      const answers = Vue.reactive({});
      // Состояние сохранения по навыку: 'saving' | 'saved' | 'error'.
      const status = Vue.reactive({});
      const errors = Vue.reactive({});
      const position = Vue.ref(null);
      const mandatory = Vue.ref([]);
      const missing = Vue.ref([]);
      const completing = Vue.ref(false);
      const completeError = Vue.ref('');
      const calcError = Vue.ref(false);
      const result = Vue.ref(null);

      const info = Vue.computed(() => D.info(direction.value) || { title: '', cover: '' });
      const skills = Vue.computed(() =>
        (info.value.skills || []).map((code) => {
          const s = D.SKILL_INFO[code] || {};
          return {
            key: code,
            label: s.label || code,
            desc: s.desc || '',
            section: s.section || 'Другое',
            mandatory: mandatory.value.includes(code),
          };
        })
      );
      const sections = Vue.computed(() => {
        const out = [];
        skills.value.forEach((s) => {
          let sec = out.find((x) => x.title === s.section);
          if (!sec) out.push((sec = { title: s.section, skills: [] }));
          sec.skills.push(s);
        });
        return out;
      });
      const answered = Vue.computed(() => skills.value.filter((s) => answers[s.key] !== undefined).length);

      async function load() {
        loading.value = true;
        loadError.value = '';
        noDirection.value = false;
        const res = await window.SkillPathAPI.getCurrentAssessment();
        loading.value = false;
        if (res.error) {
          if (res.error.status === 409) noDirection.value = true;
          else loadError.value = res.error.message;
          return;
        }
        direction.value = res.data.direction;
        position.value = res.data.position;
        mandatory.value = res.data.mandatory || [];
        Object.keys(answers).forEach((k) => delete answers[k]);
        const saved = (res.data.assessment && res.data.assessment.answers) || {};
        Object.keys(saved).forEach((k) => {
          answers[k] = saved[k];
          status[k] = 'saved';
        });
      }

      async function save(code, level) {
        answers[code] = level;
        status[code] = 'saving';
        errors[code] = '';
        const res = await window.SkillPathAPI.saveAnswer(code, level);
        if (answers[code] !== level) return; // уже выбран другой уровень, его сохранение идёт следом
        if (res.error) {
          status[code] = 'error';
          errors[code] = res.error.message;
          return;
        }
        status[code] = 'saved';
        missing.value = missing.value.filter((k) => k !== code);
      }

      // ПЛ3 п.5-8: проверка обязательных (А3), расчёт F3 на сервере, ошибка расчёта (А4).
      async function complete() {
        if (completing.value) return;
        completing.value = true;
        completeError.value = '';
        calcError.value = false;
        const res = await window.SkillPathAPI.completeAssessment();
        completing.value = false;
        if (res.error) {
          const detail = res.error.detail;
          if (res.error.status === 422 && detail && Array.isArray(detail.missing)) {
            missing.value = detail.missing;
            completeError.value = 'Укажите уровень для обязательных навыков: ' + detail.missing.length;
            await Vue.nextTick();
            const first = document.querySelector('.assess.is-missing input');
            if (first) first.focus({ preventScroll: true });
            if (first && first.scrollIntoView) first.scrollIntoView({ behavior: 'smooth', block: 'center' });
            return;
          }
          if (res.error.status === 503 || res.error.status === 0) calcError.value = true;
          completeError.value = res.error.message;
          return;
        }
        result.value = res.data;
        SkillPathStore.loadSkillMap();
        SkillPathStore.logEvent(
          'skills',
          'Оценка навыков завершена (' + info.value.title + '): готовность ' + res.data.readiness + ' %'
        );
      }

      const active = window.SkillPathStore.activePlan;
      function next() {
        router.push('/plan');
      }

      Vue.onMounted(load);
      Vue.onMounted(() => { if (!active.loaded) window.SkillPathStore.loadActivePlan(); });

      return {
        LEVELS, loading, loadError, noDirection, info, sections, skills, answers, status, errors, answered,
        position, missing, completing, completeError, calcError, result, active, load, save, next, complete,
      };
    },
    template: `
      <main class="page" id="main">
        <div class="shell view view--narrow">
          <flow-steps :current="1" />

          <state-block v-if="loading" icon="clipboard-check" title="Загружаем чек-лист…" />

          <state-block v-else-if="noDirection" icon="compass" title="Сначала выберите направление">
            <router-link class="btn btn-primary" to="/survey">Выбрать направление</router-link>
            <router-link class="btn btn-quiet" to="/catalog">Открыть каталог</router-link>
          </state-block>

          <state-block v-else-if="loadError" tone="error" icon="circle-alert" title="Не удалось загрузить чек-лист" :text="loadError">
            <button type="button" class="btn btn-primary" @click="load">Повторить</button>
          </state-block>

          <state-block v-else-if="result" icon="circle-check" title="Оценка завершена"
            :text="'Готовность к позиции «' + result.position.title + '» по направлению ' + result.direction.title + ': ' + result.readiness + '\u00a0%'">
            <button type="button" class="btn btn-primary" @click="next">{{ active.data ? 'К плану' : 'Выбрать темп' }}</button>
          </state-block>

          <template v-else>
            <header>
              <h1 class="view__title">Оценка навыков</h1>
              <p class="view__sub">{{ info.title }}<template v-if="position"> · позиция «{{ position.title }}»</template>. Ответы сохраняются сразу - можно прерваться и продолжить позже.</p>
            </header>
            <ul class="legend4" aria-label="Уровни">
              <li v-for="l in LEVELS" :key="l.value"><b>{{ l.label }}</b>{{ l.text }}</li>
            </ul>

            <section v-for="sec in sections" :key="sec.title" class="sheet">
              <h2 class="sheet__title">{{ sec.title }}</h2>
              <ul class="rows">
                <li v-for="s in sec.skills" :key="s.key">
                  <div class="assess" :class="{ 'is-missing': missing.includes(s.key) }">
                    <div class="assess__text">
                      <p class="assess__name">{{ s.label }}<small v-if="s.mandatory">обязательный</small></p>
                      <p class="assess__desc">{{ s.desc }}</p>
                      <p class="assess__note is-bad" v-if="missing.includes(s.key)">Укажите уровень - навык обязательный</p>
                      <p class="assess__note is-bad" v-else-if="status[s.key] === 'error'" role="alert">Не сохранено: {{ errors[s.key] }} <button type="button" class="text-link" @click="save(s.key, answers[s.key])">Повторить</button></p>
                      <p class="assess__note" v-else aria-live="polite">{{ status[s.key] === 'saving' ? 'Сохраняем…' : status[s.key] === 'saved' ? 'Сохранено' : '' }}</p>
                    </div>
                    <div class="levels4" role="radiogroup" :aria-label="'Уровень: ' + s.label">
                      <label v-for="l in LEVELS" :key="l.value" :title="l.text" :class="{ 'is-on': answers[s.key] === l.value }">
                        <input type="radio" :name="'skill-' + s.key" :value="l.value" :checked="answers[s.key] === l.value" :aria-label="l.label + ' - ' + l.text" @change="save(s.key, l.value)" />
                        {{ l.label }}
                      </label>
                    </div>
                  </div>
                </li>
              </ul>
            </section>

            <div v-if="completeError" class="alert" role="alert">
              <p>{{ completeError }}</p>
              <button v-if="calcError" type="button" class="btn btn-quiet" :disabled="completing" @click="complete">Повторить расчёт</button>
            </div>

            <div class="bar">
              <span class="bar__info" aria-live="polite">
                <span class="bar__track" aria-hidden="true"><i :style="{ transform: 'scaleX(' + (skills.length ? answered / skills.length : 0) + ')' }"></i></span>
                {{ answered }} из {{ skills.length }}
              </span>
              <button class="btn btn-primary" type="button" :disabled="completing" @click="complete">{{ completing ? 'Считаем…' : 'Завершить оценку' }}</button>
            </div>
          </template>
        </div>
      </main>
    `,
  };
})();
