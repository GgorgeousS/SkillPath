(function () {
  'use strict';

  window.SkillPathComponents = window.SkillPathComponents || {};

  window.SkillPathComponents.Knowledge = {
    name: 'Knowledge',
    components: { StateBlock: window.SkillPathComponents.StateBlock },
    setup() {
      const D = window.SkillPathDirections;
      const route = VueRouter.useRoute();
      const query = Vue.ref(typeof route.query.q === 'string' ? route.query.q : '');
      Vue.watch(() => route.query.q, (q) => { query.value = typeof q === 'string' ? q : ''; });
      const TYPE_TITLES = { article: 'статья', course: 'курс', video: 'видео', documentation: 'документация' };

      const items = Vue.computed(() => {
        const q = query.value.trim().toLowerCase();
        return D.ALL.map((key) => {
          const i = D.info(key);
          return {
            key,
            title: i.title,
            summary: i.summary,
            tasks: i.tasks,
            resources: D.materialsOf(key).map((m) => ({ ...m, typeTitle: TYPE_TITLES[m.type] || m.type })),
            skills: i.skills.map((s) => D.SKILL_INFO[s]).filter(Boolean),
          };
        }).filter((it) => {
          if (!q) return true;
          const hay = [it.title, it.summary, it.tasks.join(' ')]
            .concat(it.skills.map((s) => s.label + ' ' + s.desc))
            .concat(it.resources.map((r) => r.title))
            .join(' ')
            .toLowerCase();
          return hay.includes(q);
        });
      });

      return { query, items };
    },
    template: `
      <main class="page" id="main">
        <div class="shell view view--narrow">
          <header>
            <h1 class="view__title">База знаний</h1>
            <p class="view__sub">Профессии, навыки и где их изучать.</p>
          </header>

          <div class="field kb-search">
            <label class="label" for="kb-search">Поиск</label>
            <input id="kb-search" class="input" type="search" v-model="query" placeholder="Например: SQL, Figma, Docker" />
          </div>

          <div aria-live="polite">
            <div class="sheet" v-if="items.length">
              <ul class="rows">
                <li v-for="it in items" :key="it.key">
                  <details class="kb">
                    <summary><b>{{ it.title }}</b><span>{{ it.summary }}</span></summary>
                    <h3>Навыки</h3>
                    <dl>
                      <template v-for="s in it.skills" :key="s.label"><dt>{{ s.label }}</dt><dd>{{ s.desc }}</dd></template>
                    </dl>
                    <h3>Примеры задач</h3>
                    <ul><li v-for="t in it.tasks" :key="t">{{ t }}</li></ul>
                    <h3>Где изучать</h3>
                    <ul>
                      <li v-for="r in it.resources" :key="r.id"><a :href="r.url" target="_blank" rel="noopener noreferrer">{{ r.title }}</a> - {{ r.typeTitle }}</li>
                    </ul>
                  </details>
                </li>
              </ul>
            </div>
            <state-block v-else icon="search" title="Ничего не найдено" text="Попробуйте другой запрос.">
              <button type="button" class="btn btn-quiet" @click="query = ''">Сбросить поиск</button>
            </state-block>
          </div>
        </div>
      </main>
    `,
  };
})();
