(function () {
  'use strict';
  const DailyDay = {
    props: ['plan', 'day', 'pending', 'finishing', 'today', 'tomorrow', 'fmt'],
    emits: ['mark'],
    setup(props) {
      const minutes = Vue.computed(() => props.day.tasks.reduce((sum, task) => sum + task.minutes, 0));
      const materials = Vue.computed(() => {
        const links = new Map();
        for (const task of props.day.tasks) {
          if (task.topic_url) links.set(task.topic_url, task.topic_section);
          else {
            const step = props.plan.steps.find(s => s.skill.code === task.skill_code);
            for (const m of step?.materials || []) links.set(m.url, m.title);
          }
        }
        return [...links].map(([url, title]) => ({ url, title }));
      });
      return { minutes, materials };
    },
    template: `
      <section class="daily-day" :class="{ 'daily-day--today': day.date === today, 'daily-day--tomorrow': day.date === tomorrow }">
        <h3>День {{ day.number }}<span v-if="day.date === today" class="daily-day__status">Сегодня</span><span v-else-if="day.date === tomorrow" class="daily-day__status">Завтра</span><time :datetime="day.date">{{ fmt(day.date) }} · {{ minutes }} мин</time></h3>
        <ul class="daily-list"><li v-for="task in day.tasks" :key="task.id" :class="{ 'is-done': task.done }">
          <label><input type="checkbox" :checked="task.done" :disabled="pending.has(task.id) || finishing || plan.status !== 'active'" @change="$emit('mark', task, $event)" /><span>{{ task.title }}</span></label>
        </li></ul>
        <details v-if="materials.length" class="daily-materials"><summary>Материалы дня</summary><ul><li v-for="m in materials" :key="m.url"><a :href="m.url" target="_blank" rel="noopener noreferrer">{{ m.title }}</a></li></ul></details>
      </section>`,
  };
  window.SkillPathComponents.DailyPlan = {
    name: 'DailyPlan',
    components: { DailyDay },
    props: { plan: { type: Object, required: true }, compact: Boolean },
    setup(props) {
      const time = window.SkillPathTime;
      const pending = Vue.reactive(new Map());
      const finishing = Vue.ref(false);
      let sending = false;
      const error = Vue.ref('');
      const confirmation = Vue.ref(null);
      const pendingTask = Vue.ref(null);
      const today = Vue.ref(time.today());
      const timer = setInterval(() => { today.value = time.today(); }, 60000);
      Vue.onBeforeUnmount(() => clearInterval(timer));
      const tomorrow = Vue.computed(() => {
        const date = new Date(today.value + 'T12:00:00Z');
        date.setUTCDate(date.getUTCDate() + 1);
        return date.toISOString().slice(0, 10);
      });
      const tasks = Vue.computed(() => (props.plan.daily_tasks || []).map(task => (
        pending.has(task.id) ? { ...task, done: pending.get(task.id).done } : task
      )));
      const progress = Vue.computed(() => {
        if (!pending.size) return props.plan.daily_progress;
        const done = tasks.value.filter(task => task.done);
        const minutes = items => items.reduce((sum, task) => sum + task.minutes, 0);
        const total = minutes(tasks.value);
        return { done: done.length, total: tasks.value.length, percent: total ? Math.round(100 * minutes(done) / total) : 0 };
      });
      const dayNumber = date => {
        const first = tasks.value[0]?.date;
        return first ? Math.round((new Date(date + 'T12:00:00Z') - new Date(first + 'T12:00:00Z')) / 86400000) + 1 : 1;
      };
      const days = Vue.computed(() => {
        const grouped = new Map();
        for (const task of tasks.value) {
          if (!grouped.has(task.date)) grouped.set(task.date, []);
          grouped.get(task.date).push(task);
        }
        return [...grouped].map(([date, items]) => ({ date, tasks: items, number: dayNumber(date) }));
      });
      const todayDay = Vue.computed(() => days.value.find(d => d.date === today.value));
      const tomorrowDay = Vue.computed(() => days.value.find(d => d.date === tomorrow.value));
      // Если за вчера осталась одна задача, показываем только её, а не весь вчерашний список.
      const overdueDays = Vue.computed(() => days.value
        .filter(day => day.date < today.value)
        .map(day => ({ ...day, tasks: day.tasks.filter(task => !task.done) }))
        .filter(day => day.tasks.length));
      const weeks = Vue.computed(() => {
        const grouped = new Map();
        for (const day of days.value) {
          const number = Math.floor((day.number - 1) / 7) + 1;
          if (!grouped.has(number)) grouped.set(number, []);
          grouped.get(number).push(day);
        }
        return [...grouped].map(([number, items]) => {
          const titles = new Set();
          for (const day of items) for (const task of day.tasks) {
            const skill = props.plan.steps.find(s => s.skill.code === task.skill_code)?.skill.title;
            titles.add(task.topic_section || skill);
          }
          return { number, days: items, title: [...titles].filter(Boolean).join(' + '),
            done: items.every(d => d.tasks.every(t => t.done)) };
        });
      });
      const currentWeek = Vue.computed(() => weeks.value.find(w => !w.done) || weeks.value[weeks.value.length - 1]);
      const openWeek = week => week.number === currentWeek.value?.number || week.days.some(d => d.date === today.value || d.date === tomorrow.value);
      // Последняя галочка завершает план, поэтому запрашиваем подтверждение до отправки.
      function mark(task, event) {
        const done = event.target.checked;
        if (pending.has(task.id) || finishing.value || props.plan.status !== 'active') {
          event.target.checked = task.done;
          return;
        }
        if (done && !task.done && !tasks.value.some(other => other.id !== task.id && !other.done)) {
          event.target.checked = task.done;
          pendingTask.value = task;
          confirmation.value.showModal();
          return;
        }
        return saveMark(task, done);
      }
      function closeConfirmation() {
        confirmation.value.close();
        pendingTask.value = null;
      }
      function finishPlan() {
        const task = tasks.value.find(task => task.id === pendingTask.value?.id);
        closeConfirmation();
        if (task && !task.done && props.plan.status === 'active') return saveMark(task, true, true);
      }
      function saveMark(task, done, finalTask = false) {
        if (finalTask) finishing.value = true;
        error.value = '';
        pending.set(task.id, { task, done, planId: props.plan.id });
        return flushMarks();
      }

      async function flushMarks() {
        if (sending) return;
        sending = true;
        const store = SkillPathStore;
        let refreshMap = false;
        try {
          // Отмечаем сразу, но отправляем по очереди, чтобы ответы не перезаписывали друг друга.
          while (pending.size) {
            const [taskId, item] = pending.entries().next().value;
            const before = store.activePlan.data;
            if (before?.id !== item.planId || before.status !== 'active') break;
            const res = await SkillPathAPI.markTask(taskId, item.done);
            if (store.activePlan.data?.id !== item.planId) break;
            if (res.error) {
              error.value = 'Не удалось сохранить все отметки. ' + res.error.message;
              break;
            }
            refreshMap ||= res.data.steps.some((step, index) => step.done !== before.steps[index]?.done);
            store.setActivePlan(res.data);
            // Сначала обновляем данные с сервера, затем убираем временную отметку.
            await Vue.nextTick();
            pending.delete(taskId);
            if (item.done) store.logEvent('plan', 'Выполнено задание: ' + item.task.title);
          }
        } catch {
          error.value = 'Не удалось сохранить все отметки. Попробуйте ещё раз.';
        } finally {
          pending.clear();
          finishing.value = false;
          sending = false;
          if (refreshMap) store.loadSkillMap();
        }
      }
      const fmt = date => time.formatDate(date, {
        day: 'numeric', month: 'long',
        ...(date.slice(0, 4) !== today.value.slice(0, 4) ? { year: 'numeric' } : {}),
      });
      return {
        pending, finishing, progress, error, confirmation, pendingTask, todayDay, tomorrowDay, overdueDays,
        weeks, currentWeek, openWeek, mark, closeConfirmation, finishPlan, fmt, today, tomorrow,
      };
    },
    template: `
      <section class="daily-plan" aria-label="Ежедневные задания">
        <p v-if="progress" class="daily-plan__progress">Выполнено {{ progress.done }} из {{ progress.total }} заданий · {{ progress.percent }}%</p>
        <p v-if="pending.size" role="status">Сохраняем отметки…</p>
        <p class="form-error" role="alert" v-if="error">{{ error }}</p>
        <dialog ref="confirmation" class="alert daily-plan__dialog" aria-label="Завершить план?" @cancel.prevent="closeConfirmation">
          <p><strong>Завершить план?</strong></p>
          <p>«{{ pendingTask?.title }}» — последнее задание. После завершения плана отметки нельзя будет изменить.</p>
          <div class="view__actions">
            <button type="button" class="btn btn-primary" @click="finishPlan">Завершить план</button>
            <button type="button" class="btn btn-quiet" autofocus @click="closeConfirmation">Отмена</button>
          </div>
        </dialog>
        <template v-if="compact">
          <h2 v-if="currentWeek" class="daily-plan__heading">Неделя {{ currentWeek.number }} — {{ currentWeek.title }}</h2>
          <daily-day v-if="todayDay" :plan="plan" :day="todayDay" :pending="pending" :finishing="finishing" :today="today" :tomorrow="tomorrow" :fmt="fmt" @mark="mark" />
          <p v-else>На сегодня заданий нет.</p>
          <details v-if="overdueDays.length" class="daily-week" :open="overdueDays.length <= 3">
            <summary>Просроченные задания</summary>
            <daily-day v-for="day in overdueDays" :key="day.date" :plan="plan" :day="day" :pending="pending" :finishing="finishing" :today="today" :tomorrow="tomorrow" :fmt="fmt" @mark="mark" />
          </details>
          <daily-day v-if="tomorrowDay" :plan="plan" :day="tomorrowDay" :pending="pending" :finishing="finishing" :today="today" :tomorrow="tomorrow" :fmt="fmt" @mark="mark" />
          <router-link class="btn btn-quiet" to="/plan">Открыть весь план</router-link>
        </template>
        <template v-else>
          <details v-for="week in weeks" :key="week.number" class="daily-week" :open="openWeek(week)">
            <summary>Неделя {{ week.number }} — {{ week.title }}<span v-if="week.done"> · выполнено</span></summary>
            <daily-day v-for="day in week.days" :key="day.date" :plan="plan" :day="day" :pending="pending" :finishing="finishing" :today="today" :tomorrow="tomorrow" :fmt="fmt" @mark="mark" />
          </details>
        </template>
      </section>
    `,
  };
})();
