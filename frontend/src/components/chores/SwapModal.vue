<script setup>
import { computed, ref } from 'vue'
import ChoreIcon from './ChoreIcon.vue'

const props = defineProps({
  chore: { type: Object, required: true },
  members: { type: Array, required: true },
  currentUserId: { type: Number, required: true },
  saving: { type: Boolean, default: false },
})

const emit = defineEmits(['close', 'submit'])

const candidates = computed(() => props.members.filter((m) => m.id !== props.currentUserId))
const targetUserId = ref(candidates.value[0]?.id || null)
const message = ref('')

function handleSubmit() {
  if (!targetUserId.value) return
  emit('submit', {
    assignmentId: props.chore.current_assignment.id,
    targetUserId: targetUserId.value,
    message: message.value.trim(),
  })
}
</script>

<template>
  <div
    class="fixed inset-0 z-50 flex items-end justify-center bg-slate-900/40 p-0 backdrop-blur-[2px] sm:items-center sm:p-4"
    @mousedown.self="emit('close')"
  >
    <div
      class="max-h-[92vh] w-full overflow-y-auto rounded-t-3xl bg-white p-5 shadow-2xl sm:max-w-lg sm:rounded-2xl sm:p-6"
    >
      <div class="mb-4 flex items-center justify-between">
        <h2 class="text-xl font-bold text-slate-900">Zamenjava termina</h2>
        <button
          type="button"
          class="rounded-lg p-2 text-slate-500 hover:bg-slate-100"
          aria-label="Zapri"
          @click="emit('close')"
        >
          <ChoreIcon name="close" />
        </button>
      </div>

      <p class="mb-4 text-sm text-slate-600">
        Pošlji prošnjo cimru za prevzem trenutne izmene opravila
        <b class="text-slate-900">{{ chore.title }}</b>. Po potrditvi ostane nadaljnji krožni red
        nespremenjen.
      </p>

      <form class="space-y-4" @submit.prevent="handleSubmit">
        <label class="block text-sm font-medium text-slate-700">
          Komu želiš poslati prošnjo?
          <select
            v-model.number="targetUserId"
            required
            class="mt-1.5 h-11 w-full rounded-xl border border-slate-200 bg-white px-3.5 outline-none focus:border-teal-500"
          >
            <option v-for="m in candidates" :key="m.id" :value="m.id">
              {{ m.name }}
            </option>
          </select>
        </label>

        <label class="block text-sm font-medium text-slate-700">
          Kratko sporočilo <span class="font-normal text-slate-400">(neobvezno)</span>
          <input
            v-model="message"
            type="text"
            maxlength="200"
            placeholder="npr. Ta vikend me ni v stanovanju"
            class="mt-1.5 h-11 w-full rounded-xl border border-slate-200 bg-white px-3.5 outline-none transition focus:border-teal-500 focus:ring-3 focus:ring-teal-500/10"
          />
        </label>

        <div class="flex gap-3 pt-1">
          <button
            type="button"
            class="inline-flex min-h-11 flex-1 items-center justify-center rounded-xl border border-slate-200 bg-white px-4 text-sm font-semibold text-slate-700 hover:bg-slate-50"
            @click="emit('close')"
          >
            Prekliči
          </button>
          <button
            type="submit"
            :disabled="saving || !targetUserId"
            class="inline-flex min-h-11 flex-1 items-center justify-center rounded-xl bg-teal-600 px-4 text-sm font-semibold text-white shadow-sm hover:bg-teal-700 disabled:opacity-50"
          >
            {{ saving ? 'Pošiljanje...' : 'Pošlji prošnjo' }}
          </button>
        </div>
      </form>
    </div>
  </div>
</template>
