<script setup>
import { computed } from 'vue'
import { formatDueDateSl } from '../../api/chores'
import ChoreIcon from './ChoreIcon.vue'

const props = defineProps({
  chore: { type: Object, required: true },
  busy: { type: Boolean, default: false },
})

const emit = defineEmits(['complete', 'edit', 'deactivate', 'swap'])

const current = computed(() => props.chore.current_assignment)
const assignee = computed(() => current.value?.assigned_to)
const status = computed(() => current.value?.display_status || 'Prihaja')
const isOverdue = computed(() => Boolean(current.value?.is_overdue))
const isMine = computed(() => Boolean(current.value?.is_mine))

const badgeClass = computed(() => {
  if (status.value === 'Zamuja') return 'bg-red-50 text-red-700'
  if (status.value === 'Opravljeno') return 'bg-emerald-50 text-emerald-700'
  return 'bg-amber-50 text-amber-700'
})

const formattedDue = computed(() => formatDueDateSl(current.value?.due_at))
</script>

<template>
  <div
    class="rounded-2xl border bg-white p-4 shadow-[0_2px_10px_rgba(15,23,42,.035)] transition"
    :class="isOverdue ? 'border-red-200/90' : 'border-slate-200/80'"
  >
    <div class="flex items-start justify-between gap-3">
      <div>
        <span :class="badgeClass" class="rounded-full px-2.5 py-1 text-xs font-semibold">
          {{ status }}
        </span>
        <h3 class="mt-3 text-base font-bold text-slate-900">{{ chore.title }}</h3>
        <p v-if="chore.description" class="mt-0.5 text-xs text-slate-500">
          {{ chore.description }}
        </p>
      </div>

      <div class="flex items-center gap-1">
        <span class="mr-1 text-xs text-slate-500">{{ chore.recurrence_display }}</span>
        <button
          type="button"
          class="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-100 hover:text-teal-700"
          title="Uredi opravilo"
          aria-label="Uredi opravilo"
          @click="emit('edit', chore)"
        >
          <ChoreIcon name="edit" :size="16" />
        </button>
        <button
          type="button"
          class="rounded-lg p-1.5 text-slate-400 transition hover:bg-red-50 hover:text-red-600"
          title="Deaktiviraj opravilo"
          aria-label="Deaktiviraj opravilo"
          @click="emit('deactivate', chore)"
        >
          <ChoreIcon name="trash" :size="16" />
        </button>
      </div>
    </div>

    <div v-if="current && assignee" class="mt-4 flex items-center gap-3 rounded-xl bg-slate-50 p-3">
      <span
        :class="assignee.color"
        class="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-sm font-semibold text-white"
      >
        {{ assignee.initials }}
      </span>
      <div class="min-w-0 flex-1">
        <p class="truncate text-sm font-semibold text-slate-900">
          {{ assignee.name }}
          <span v-if="isMine" class="ml-1 text-xs font-normal text-teal-700">(ti)</span>
        </p>
        <p class="text-xs" :class="isOverdue ? 'font-medium text-red-600' : 'text-slate-500'">
          Rok: {{ formattedDue }}
        </p>
      </div>

      <button
        v-if="isMine"
        type="button"
        :disabled="busy"
        class="hidden min-h-11 items-center justify-center rounded-xl bg-teal-600 px-4 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-teal-700 disabled:opacity-50 sm:inline-flex"
        @click="emit('complete', current.id)"
      >
        Označi kot opravljeno
      </button>
    </div>

    <div class="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
      <p>
        Naslednjič:
        <b class="text-slate-700">{{ chore.next_assignee?.name || '—' }}</b>
      </p>

      <div v-if="chore.pending_swap" class="rounded-full bg-blue-50 px-2.5 py-1 font-medium text-blue-700">
        Zamenjava v čakanju → {{ chore.pending_swap.target_user?.name }}
      </div>
      <button
        v-else-if="isMine && current"
        type="button"
        class="inline-flex items-center gap-1 rounded-lg px-2 py-1 font-semibold text-teal-700 transition hover:bg-teal-50"
        @click="emit('swap', chore)"
      >
        <ChoreIcon name="swap" :size="14" />
        Zamenjaj termin
      </button>
    </div>

    <button
      v-if="isMine && current"
      type="button"
      :disabled="busy"
      class="mt-3 inline-flex min-h-11 w-full items-center justify-center rounded-xl bg-teal-600 px-4 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-teal-700 disabled:opacity-50 sm:hidden"
      @click="emit('complete', current.id)"
    >
      Označi kot opravljeno
    </button>
  </div>
</template>
