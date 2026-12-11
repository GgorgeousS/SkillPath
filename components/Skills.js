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

  // Копия для экранов на старой шкале (карта, план, прогресс, профиль) - удалить в задаче 3.3.
  const LEGACY = ['no', 'mid', 'mid', 'yes'];

  // ПЛ3: чек-лист по разделам с автосохранением ответов (SAVE_ANSWER), завершение по F3; А1 - А4.
  window.SkillPathComponents.Skills = {
    name: 'Skills',
    setup() {
      const state = SkillPathStore.state;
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

      function mirror(code, level) {
        state.skills[code] = LEGACY[level];
      }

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
          mirror(k, saved[k]);
        });
        SkillPathStore.ensureSkills(skills.value.map((s) => s.key));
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
        mirror(code, level);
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
            const first = document.querySelector('.skill-item.is-missing');
            if (first && first.scrollIntoView) first.scrollIntoView({ behavior: 'smooth', block: 'center' });
            return;
          }
          if (res.error.status === 503 || res.error.status === 0) calcError.value = true;
          completeError.value = res.error.message;
          return;
        }
        result.value = res.data;
        SkillPathStore.logEvent(
          'skills',
          'Оценка навыков завершена (' + info.value.title + '): готовность ' + res.data.readiness + ' %'
        );
      }

      const resultDate = Vue.computed(() =>
        result.value ? new Date(result.value.completed_at).toLocaleString('ru-RU', { dateStyle: 'long', timeStyle: 'short' }) : ''
      );

      function next() {
        router.push('/roadmap');
      }

      Vue.onMounted(load);

      return {
        LEVELS, loading, loadError, noDirection, info, sections, skills, answers, status, errors, answered,
        position, missing, completing, completeError, calcError, result, resultDate, load, save, next, complete,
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
                <img class="logo-mini" src="./assets/logo-mark.png" alt="" />
              </div>
            </div>
            <p class="subtitle">Оценка навыков</p>

            <div class="content compact">
              <div v-if="loading" class="note" aria-live="polite">Загружаем чек-лист…</div>

              <div v-else-if="noDirection" class="note" role="alert">
                <div><strong>Направление не выбрано.</strong> Чтобы оценить навыки, сначала выберите целевое направление.</div>
                <div class="actions" style="margin-top:10px">
                  <router-link class="btn-ghost" to="/survey">Выбрать направление</router-link>
                  <router-link class="btn-ghost" to="/compare">Каталог направлений</router-link>
                </div>
              </div>

              <div v-else-if="loadError" class="note error" role="alert">
                <div>Не удалось загрузить чек-лист: {{ loadError }}</div>
                <div class="actions" style="margin-top:10px">
                  <button type="button" class="btn-ghost" @click="load">Повторить</button>
                </div>
              </div>

              <template v-else-if="result">
                <div class="note success" role="status">
                  <div class="h2">Оценка завершена</div>
                  <p style="margin-top:6px">
                    Готовность к позиции «{{ result.position.title }}» по направлению {{ result.direction.title }}:
                    <strong>{{ result.readiness }} %</strong>
                  </p>
                  <p class="small">{{ resultDate }}. Результат сохранён в истории оценок.</p>
                </div>
              </template>

              <template v-else>
                <div class="hint" role="note">
                  <strong>Шаг 2 из 4.</strong> Укажите уровень каждого навыка. Ответы сохраняются сразу - можно прерваться и продолжить позже.
                </div>

                <div class="h2" style="margin-top:12px">{{ info.title }}</div>
                <p class="small" aria-live="polite">
                  Отвечено {{ answered }} из {{ skills.length }}<span v-if="position">. Готовность считается для позиции «{{ position.title }}», обязательные навыки отмечены</span>
                </p>

                <div class="note level-legend">
                  <div v-for="l in LEVELS" :key="l.value"><strong>{{ l.label }}</strong> - {{ l.text }}</div>
                </div>

                <section v-for="sec in sections" :key="sec.title" class="skill-section">
                  <h2 class="h2">{{ sec.title }}</h2>
                  <div class="list skill-list">
                    <div
                      v-for="s in sec.skills"
                      :key="s.key"
                      class="list-item skill-item"
                      :class="{ 'is-error': status[s.key] === 'error', 'is-missing': missing.includes(s.key) }"
                    >
                      <div class="skill-head">
                        <span class="title">{{ s.label }} <span v-if="s.mandatory" class="tag">обязательный</span></span>
                        <span class="small skill-status" aria-live="polite">
                          <template v-if="status[s.key] === 'saving'">Сохраняем…</template>
                          <template v-else-if="status[s.key] === 'saved'">Сохранено</template>
                        </span>
                      </div>
                      <p class="small">{{ s.desc }}</p>
                      <p v-if="missing.includes(s.key)" class="small skill-missing">Укажите уровень - навык обязательный</p>
                      <div class="levels" role="radiogroup" :aria-label="'Уровень: ' + s.label">
                        <label v-for="l in LEVELS" :key="s.key + '-' + l.value" class="level" :title="l.text">
                          <input
                            type="radio"
                            :name="'skill-' + s.key"
                            :value="l.value"
                            :checked="answers[s.key] === l.value"
                            @change="save(s.key, l.value)"
                          />
                          <span class="level-label">{{ l.label }} - {{ l.text }}</span>
                        </label>
                      </div>
                      <div v-if="status[s.key] === 'error'" class="note error" role="alert" style="margin-top:8px">
                        Не сохранено: {{ errors[s.key] }}
                        <button type="button" class="btn-ghost btn-small" @click="save(s.key, answers[s.key])">Повторить</button>
                      </div>
                    </div>
                  </div>
                </section>

                <div v-if="completeError" class="note error" role="alert" style="margin-top:12px">
                  <div>{{ completeError }}</div>
                  <div v-if="calcError" class="actions" style="margin-top:10px">
                    <button type="button" class="btn-ghost" :disabled="completing" @click="complete">Повторить расчёт</button>
                  </div>
                </div>
              </template>
            </div>

            <div class="sticky-footer" v-if="!loading && !noDirection && !loadError">
              <button v-if="result" class="btn btn-primary" type="button" @click="next">К карте навыков</button>
              <button v-else class="btn btn-primary" type="button" :disabled="completing" @click="complete">
                {{ completing ? 'Считаем…' : 'Завершить оценку' }}
              </button>
            </div>
          </div>
        </div>
      </main>
    `,
  };
})();
