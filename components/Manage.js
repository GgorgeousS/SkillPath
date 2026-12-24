(function () {
  'use strict';

  const kinds = { direction: 'Направления', skill: 'Навыки', area: 'Области интересов', material: 'Материалы' };
  const sections = ['Основы', 'Языки и технологии', 'Инструменты', 'Практики'];
  const types = { article: 'Статья', course: 'Курс', video: 'Видео', documentation: 'Документация' };
  const clone = (value) => JSON.parse(JSON.stringify(value));

  const ContentPicker = {
    props: { modelValue: Array, items: Array, label: String },
    emits: ['update:modelValue'],
    setup(props, { emit }) {
      const filter = Vue.ref('');
      const filtered = Vue.computed(() => props.items.filter((item) => item.data.title.toLowerCase().includes(filter.value.toLowerCase())));
      function toggle(id) {
        const values = new Set(props.modelValue);
        if (values.has(id)) values.delete(id);
        else values.add(id);
        emit('update:modelValue', [...values].sort((a, b) => a - b));
      }
      return { filter, filtered, toggle };
    },
    template: `
      <fieldset class="manage-picker">
        <legend>{{ label }} · выбрано {{ modelValue.length }}</legend>
        <input type="search" class="input" v-model="filter" :aria-label="'Поиск: ' + label" placeholder="Поиск" />
        <div class="manage-picker__items" tabindex="0" :aria-label="label">
          <label v-for="item in filtered" :key="item.id">
            <input type="checkbox" :checked="modelValue.includes(item.id)" @change="toggle(item.id)" />
            <span>{{ item.data.title }}</span>
          </label>
          <p v-if="!filtered.length">Записей не найдено.</p>
        </div>
      </fieldset>
    `,
  };

  window.SkillPathComponents.Manage = {
    components: { ContentPicker },
    setup() {
      const api = window.SkillPathAPI;
      const content = Vue.ref({ direction: [], skill: [], area: [], material: [] });
      const drafts = Vue.ref([]);
      const baseRevision = Vue.ref('');
      const kind = Vue.ref('direction');
      const filter = Vue.ref('');
      const selected = Vue.ref('');
      const draftId = Vue.ref(null);
      const revision = Vue.ref(0);
      const formBase = Vue.ref('');
      const form = Vue.ref(null);
      const saved = Vue.ref('');
      const busy = Vue.ref(false);
      const error = Vue.ref('');
      const notice = Vue.ref('');
      const versions = Vue.ref([]);
      const snapshot = Vue.ref(null);
      const moreVersions = Vue.ref(false);
      const dirty = Vue.computed(() => form.value && JSON.stringify(form.value) !== saved.value);
      const items = Vue.computed(() => content.value[kind.value].filter((r) => r.data.title.toLowerCase().includes(filter.value.toLowerCase())));
      const affected = Vue.computed(() => {
        if (!form.value) return [];
        const id = Number(selected.value);
        const skillIds = new Set(kind.value === 'skill' ? [id] : form.value.skills || []);
        if (kind.value === 'material') {
          const old = content.value.material.find((r) => r.id === id);
          (old?.data.skills || []).forEach((value) => skillIds.add(value));
        }
        return content.value.direction.filter((r) =>
          kind.value === 'direction' ? r.id === id : kind.value === 'area' ? r.data.areas.includes(id) : r.data.skills.some((s) => skillIds.has(s)));
      });
      const prerequisites = Vue.computed(() => content.value.skill.filter((r) => String(r.id) !== selected.value));
      const originalPositionCount = Vue.computed(() =>
        content.value.direction.find((r) => String(r.id) === selected.value)?.data.positions.length || 3);

      function leave() {
        return !dirty.value || window.confirm('Оставить несохранённые изменения и открыть другую запись?');
      }
      function open(data, key, draft = null) {
        if (!leave()) return;
        form.value = clone(data);
        saved.value = JSON.stringify(form.value);
        selected.value = String(key);
        draftId.value = draft?.id || null;
        revision.value = draft?.revision || 0;
        formBase.value = draft?.base_revision || baseRevision.value;
        versions.value = [];
        snapshot.value = null;
        moreVersions.value = false;
        error.value = '';
      }
      function choose(key) {
        const draft = drafts.value.find((r) => r.entity_type === kind.value && r.entity_key === String(key));
        const item = content.value[kind.value].find((r) => r.id === Number(key));
        if (draft) open(draft.data, key, draft);
        else if (item) open(item.data, key);
      }
      function switchKind(value) {
        if (!leave()) return;
        form.value = null;
        kind.value = value;
        filter.value = '';
        selected.value = '';
        versions.value = [];
        snapshot.value = null;
        notice.value = '';
      }
      function openDraft(draft) {
        if (!leave()) return;
        form.value = null;
        kind.value = draft.entity_type;
        open(draft.data, draft.entity_key, draft);
      }
      function create() {
        const base = { title: '' };
        if (kind.value === 'direction') Object.assign(base, {
          code: '', description: '', typical_tasks: '', entry_threshold: 1, demand: 1, status: 'published', skills: [], areas: [],
          positions: [{ code: 'junior', title: 'Джун', requirements: [] }, { code: 'middle', title: 'Мидл', requirements: [] }, { code: 'senior', title: 'Сеньор', requirements: [] }],
        });
        if (kind.value === 'skill') Object.assign(base, {
          code: '', description: '', section: sections[0], weight: 1, hours_per_level: 10, prerequisites: [], materials: [],
        });
        if (kind.value === 'area') Object.assign(base, { description: '' });
        if (kind.value === 'material') Object.assign(base, { type: 'article', url: '', difficulty: 1, status: 'published', skills: [] });
        open(base, 'new:' + crypto.randomUUID());
      }
      async function refresh() {
        const result = await api.manageCatalogue();
        if (result.error) throw new Error(result.error.message);
        content.value = result.data.catalogue;
        drafts.value = result.data.drafts;
        baseRevision.value = result.data.base_revision;
      }
      async function task(action) {
        if (busy.value) return;
        busy.value = true;
        error.value = notice.value = '';
        try { await action(); }
        catch (e) { error.value = e.message; }
        finally { busy.value = false; }
      }
      function check(result) {
        if (result.error) throw new Error(result.error.message);
        return result.data;
      }
      function save() {
        task(async () => {
          const data = { ...form.value };
          if (kind.value === 'material') {
            data.language = (data.language || '').trim() || null;
            if (data.duration_minutes === '') data.duration_minutes = null;
          }
          const result = check(await api.saveContentDraft({
            entity_type: kind.value, entity_key: selected.value, data, revision: revision.value, base_revision: formBase.value,
          }));
          draftId.value = result.id;
          revision.value = result.revision;
          form.value = result.data;
          saved.value = JSON.stringify(form.value);
          await refresh();
          notice.value = 'Черновик сохранён.';
        });
      }
      function publish() {
        const titles = affected.value.map((r) => r.data.title).join(', ');
        if (!window.confirm('Опубликовать изменения?' + (titles ? ' Обновятся версии направлений: ' + titles : ''))) return;
        task(async () => {
          const result = check(await api.publishContentDraft(draftId.value, {
            revision: revision.value, direction_ids: affected.value.map((r) => r.id),
          }));
          await refresh();
          form.value = null;
          choose(result.id);
          notice.value = 'Изменения опубликованы.';
        });
      }
      function discard() {
        if (!window.confirm('Удалить этот черновик?')) return;
        task(async () => {
          check(await api.discardContentDraft(draftId.value, revision.value));
          await refresh();
          form.value = null;
          draftId.value = null;
          notice.value = 'Черновик удалён.';
        });
      }
      // При изменении набора навыков обновляем требования сразу для всех позиций.
      function syncSkills(ids) {
        form.value.skills = ids;
        for (const position of form.value.positions) {
          position.requirements = ids.map((id) => position.requirements.find((r) => r.skill_id === id) || {
            skill_id: id, required_level: 0, mandatory: false,
          });
        }
      }
      function addPosition() {
        form.value.positions.push({ code: '', title: '', requirements: form.value.skills.map((id) => ({
          skill_id: id, required_level: 0, mandatory: false,
        })) });
      }
      function skillTitle(id) { return content.value.skill.find((r) => r.id === id)?.data.title || String(id); }
      function historicalSkill(id) { return snapshot.value.skills.find((r) => r.id === id)?.title || String(id); }
      function history(append = false) {
        task(async () => {
          const before = append ? versions.value[versions.value.length - 1].version : null;
          const data = check(await api.contentVersions(Number(selected.value), before));
          versions.value = append ? versions.value.concat(data.items) : data.items;
          moreVersions.value = data.items.length === 30;
        });
      }
      function viewVersion(version) {
        task(async () => { snapshot.value = check(await api.contentVersion(Number(selected.value), version)); });
      }
      VueRouter.onBeforeRouteLeave(() => leave());
      Vue.onMounted(() => task(refresh));
      return { kinds, sections, types, content, drafts, kind, filter, selected, draftId, form, busy, error, notice, dirty,
        items, affected, prerequisites, originalPositionCount, versions, snapshot, moreVersions, choose, switchKind, openDraft, create, save, publish,
        discard, syncSkills, addPosition, skillTitle, historicalSkill, history, viewVersion, reload: () => task(refresh) };
    },
    template: `
      <main class="page" id="main">
        <div class="shell view">
          <h1 class="view__title">Справочник</h1>
          <nav class="view__actions" aria-label="Разделы справочника">
            <button v-for="(label, key) in kinds" :key="key" class="btn" type="button" :aria-pressed="kind === key"
              :class="kind === key ? 'btn-primary' : 'btn-quiet'" :disabled="busy" @click="switchKind(key)">{{ label }}</button>
          </nav>
          <p v-if="error" class="form-error" role="alert">{{ error }} <button class="text-link" type="button" :disabled="busy" @click="reload">Обновить список</button></p>
          <p v-if="notice" role="status">{{ notice }}</p>
          <p v-if="busy" role="status">Обрабатываем…</p>
          <details v-if="drafts.length" class="sheet">
            <summary>Сохранённые черновики · {{ drafts.length }}</summary>
            <ul class="rows">
              <li v-for="draft in drafts" :key="draft.id">
                <button type="button" class="text-link" :disabled="busy" @click="openDraft(draft)">{{ kinds[draft.entity_type] }} · {{ draft.data.title || 'Новая запись' }}</button>
              </li>
            </ul>
          </details>
          <div class="manage-layout">
            <aside class="manage-list" aria-label="Выбор записи">
              <div class="field">
                <label class="label" for="manage-search">Поиск по названию</label>
                <input id="manage-search" class="input" type="search" v-model="filter" />
              </div>
              <label class="label" for="manage-record">{{ kinds[kind] }}</label>
              <select id="manage-record" class="select manage-record" size="8" :value="selected" :disabled="busy" @change="choose($event.target.value); $event.target.value = selected">
                <option v-for="item in items" :key="item.id" :value="String(item.id)">{{ item.data.title }}{{ item.data.status === 'archived' ? ' (архив)' : '' }}</option>
              </select>
              <button type="button" class="btn btn-quiet" :disabled="busy" @click="create">Добавить запись</button>
            </aside>
            <div class="manage-editor">
              <p v-if="!form">Выберите запись или добавьте новую.</p>
              <form v-else class="sheet" @submit.prevent="save">
                <fieldset class="manage-fields" :disabled="busy">
                  <legend class="sheet__title">{{ form.title || 'Новая запись' }}</legend>
                  <div class="field"><label class="label" for="manage-title">Название</label><input id="manage-title" class="input" v-model="form.title" maxlength="150" required /></div>
                  <div v-if="'code' in form" class="field"><label class="label" for="manage-code">Код</label><input id="manage-code" class="input" v-model="form.code" :readonly="!selected.startsWith('new:')" pattern="[a-z][a-z0-9-]{0,49}" required /></div>
                  <div v-if="'description' in form" class="field"><label class="label" for="manage-desc">Описание</label><textarea id="manage-desc" class="input textarea" v-model="form.description" :maxlength="kind === 'direction' ? 4000 : 2000" required></textarea></div>
                  <template v-if="kind === 'direction'">
                    <div class="field"><label class="label" for="manage-tasks">Примеры задач (каждая с новой строки)</label><textarea id="manage-tasks" class="input textarea" v-model="form.typical_tasks" maxlength="4000" required></textarea></div>
                    <div class="form-grid">
                      <div class="field"><label class="label" for="manage-entry">Порог входа</label><select id="manage-entry" class="select" v-model.number="form.entry_threshold"><option :value="1">Низкий</option><option :value="2">Средний</option><option :value="3">Высокий</option></select></div>
                      <div class="field"><label class="label" for="manage-demand">Востребованность</label><select id="manage-demand" class="select" v-model.number="form.demand"><option :value="1">Низкая</option><option :value="2">Средняя</option><option :value="3">Высокая</option></select></div>
                    </div>
                    <content-picker :model-value="form.skills" :items="content.skill" label="Навыки направления" @update:model-value="syncSkills" />
                    <content-picker v-model="form.areas" :items="content.area" label="Области интересов" />
                    <section v-for="(position, index) in form.positions" :key="index" class="manage-position">
                      <h2 class="sheet__title">{{ position.title || 'Новая позиция' }}</h2>
                      <div class="form-grid">
                        <div class="field"><label class="label" :for="'position-title-' + index">Название позиции</label><input :id="'position-title-' + index" class="input" v-model="position.title" maxlength="150" required /></div>
                        <div class="field"><label class="label" :for="'position-code-' + index">Код позиции</label><input :id="'position-code-' + index" class="input" v-model="position.code" :readonly="index < originalPositionCount" pattern="[a-z][a-z0-9-]{0,49}" required /></div>
                      </div>
                      <div v-for="req in position.requirements" :key="req.skill_id" class="manage-requirement">
                        <span>{{ skillTitle(req.skill_id) }}</span>
                        <label>Уровень <select class="select" v-model.number="req.required_level" :aria-label="'Уровень ' + skillTitle(req.skill_id) + ', ' + position.title"><option v-for="level in [0,1,2,3]" :key="level" :value="level">{{ level }}</option></select></label>
                        <label><input type="checkbox" v-model="req.mandatory" />Обязательный</label>
                      </div>
                      <button v-if="index >= originalPositionCount" type="button" class="text-link" @click="form.positions.splice(index, 1)">Отменить добавление позиции</button>
                    </section>
                    <button class="btn btn-quiet" type="button" @click="addPosition">Добавить позицию</button>
                  </template>
                  <template v-if="kind === 'skill'">
                    <div class="field"><label class="label" for="manage-section">Раздел</label><select id="manage-section" class="select" v-model="form.section"><option v-for="name in sections" :key="name">{{ name }}</option></select></div>
                    <div class="form-grid">
                      <div class="field"><label class="label" for="manage-weight">Вес навыка</label><input id="manage-weight" class="input" type="number" min="0.01" max="999" step="0.01" v-model.number="form.weight" required /></div>
                      <div class="field"><label class="label" for="manage-hours">Часов на уровень</label><input id="manage-hours" class="input" type="number" min="1" max="10000" step="1" v-model.number="form.hours_per_level" required /></div>
                    </div>
                    <content-picker v-model="form.prerequisites" :items="prerequisites" label="Предварительные навыки" />
                    <content-picker v-model="form.materials" :items="content.material" label="Материалы навыка" />
                  </template>
                  <template v-if="kind === 'material'">
                    <div class="field"><label class="label" for="manage-type">Тип материала</label><select id="manage-type" class="select" v-model="form.type"><option v-for="(label, code) in types" :key="code" :value="code">{{ label }}</option></select></div>
                    <div class="field"><label class="label" for="manage-url">Ссылка</label><input id="manage-url" class="input" type="url" v-model="form.url" required /><a v-if="form.url.startsWith('https://') || form.url.startsWith('http://')" :href="form.url" target="_blank" rel="noopener noreferrer">Открыть материал</a></div>
                    <div class="field"><label class="label" for="manage-difficulty">Сложность</label><select id="manage-difficulty" class="select" v-model.number="form.difficulty"><option :value="1">Начальная</option><option :value="2">Средняя</option><option :value="3">Высокая</option></select></div>
                    <content-picker v-model="form.skills" :items="content.skill" label="Связанные навыки" />
                    <div class="field"><label class="label" for="manage-language">Язык материала</label><input id="manage-language" class="input" v-model="form.language" maxlength="40" /></div>
                    <div class="field"><label class="label" for="manage-duration">Длительность, мин</label><input id="manage-duration" class="input" type="number" v-model.number="form.duration_minutes" min="1" max="2147483647" step="1" /></div>
                  </template>
                  <div class="manage-publish">
                    <div v-if="'status' in form" class="field"><label class="label" for="manage-status">Публикация</label><select id="manage-status" class="select" v-model="form.status"><option value="published">Опубликовано</option><option value="archived">В архиве</option></select></div>
                    <p v-if="affected.length">Обновятся версии направлений: {{ affected.map(r => r.data.title).join(', ') }}.</p>
                    <div class="view__actions">
                      <button class="btn btn-primary" type="submit">Сохранить черновик</button>
                      <button v-if="draftId" class="btn btn-quiet" type="button" :disabled="dirty" @click="publish">Опубликовать</button>
                      <button v-if="draftId" class="text-link" type="button" @click="discard">Удалить черновик</button>
                    </div>
                  </div>
                </fieldset>
              </form>
              <section v-if="form && kind === 'direction' && !selected.startsWith('new:')" class="manage-history">
                <button class="btn btn-quiet" type="button" :disabled="busy" @click="history()">История версий</button>
                <ul v-if="versions.length" class="rows">
                  <li v-for="version in versions" :key="version.version"><button type="button" class="text-link" :disabled="busy" @click="viewVersion(version.version)">Версия {{ version.version }} · {{ new Date(version.published_at).toLocaleString('ru-RU') }}</button></li>
                </ul>
                <button v-if="moreVersions" type="button" class="btn btn-quiet" :disabled="busy" @click="history(true)">Показать ещё</button>
                <div v-if="snapshot">
                  <h2 class="sheet__title">{{ snapshot.direction.title }} · версия {{ snapshot.direction.version }}</h2>
                  <p>{{ snapshot.direction.description }}</p>
                  <ul class="rows"><li v-for="skill in snapshot.skills" :key="skill.id">{{ skill.title }} · вес {{ skill.weight }} · {{ skill.hours_per_level }} ч/уровень</li></ul>
                  <details v-for="position in snapshot.positions" :key="position.id">
                    <summary>Требования · {{ position.title }}</summary>
                    <ul class="rows"><li v-for="req in snapshot.requirements.filter(r => r.position_id === position.id)" :key="req.id">{{ historicalSkill(req.skill_id) }} · уровень {{ req.required_level }}{{ req.mandatory ? ' · обязательный' : '' }}</li></ul>
                  </details>
                  <details><summary>Материалы версии</summary><ul class="rows"><li v-for="material in snapshot.materials" :key="material.id">{{ material.title }} · {{ material.url }}</li></ul></details>
                </div>
              </section>
            </div>
          </div>
        </div>
      </main>
    `,
  };
})();
