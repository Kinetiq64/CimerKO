<script setup>
import { computed, ref, watch } from 'vue'
import ChoreIcon from './ChoreIcon.vue'

const props = defineProps({
  members: { type: Array, required: true },
  editingChore: { type: Object, default: null },
  saving: { type: Boolean, default: false },
})

const emit = defineEmits(['close', 'save'])

const isEditing = computed(() => Boolean(props.editingChore))

const title = ref('')
const description = ref('')
const recurrence = ref('weekly')
const firstAssigneeId = ref(null)
const startDate = ref('')
const selectedParticipantIds = ref([])
const error = ref('')

function defaultTomorrowDate() {
  const d = new Date()
  d.setDate(d.getDate() + 1)
  return d.toISOString().slice(0, 10)
}

watch(
  () => [props.editingChore, props.members],
  () => {
    error.value = ''
    if (props.editingChore) {
      title.value = props.editingChore.title || ''
      description.value = props.editingChore.description || ''
      recurrence.value = props.editingChore.recurrence || 'weekly'
      startDate.value = (props.editingChore.start_due_at || '').slice(0, 10) || defaultTomorrowDate()
      selectedParticipantIds.value = (props.editingChore.participants || []).map((p) => p.id)
      firstAssigneeId.value =
        props.editingChore.current_assignment?.assigned_to?.id ||
        selectedParticipantIds.value[0] ||
        props.members[0]?.id ||
        null
    } else {
      title.value = ''
      description.value = ''
      recurrence.value = 'weekly'
      startDate.value = defaultTomorrowDate()
      selectedParticipantIds.value = props.members.map((m) => m.id)
      firstAssigneeId.value = props.members[0]?.id || null
    }
  },
  { immediate: true },
)

function toggleParticipant(id) {
  if (selectedParticipantIds.value.includes(id)) {
    selectedParticipantIds.value = selectedParticipantIds.value.filter((x) => x !== id)
  } else {
    selectedParticipantIds.value = [...selectedParticipantIds.value, id]
  }
}

function handleSubmit() {
  error.value = ''
  if (!title.value.trim()) {
    error.value = 'Vnesi naziv opravila.'
    return
  }
  if (!selectedParticipantIds.value.length) {
    error.value = 'Izberi vsaj enega sodelujočega člana.'
    return
  }

  const payload = {
    title: title.value.trim(),
    description: description.value.trim(),
    recurrence: recurrence.value,
    participant_ids: selectedParticipantIds.value,
  }

  if (!isEditing.value) {
    payload.start_due_at = startDate.value
    payload.first_assignee_id = firstAssigneeId.value
  }

  emit('save', payload)
}
</script>

<template>
  <div
    class="fixed inset-0 z-50 flex items-end justify-center bg-slate-900/40 p-0 backdrop-blur-[2px] sm:items-center sm:p-4"
    @mousedown.self="emit('close')"
  >
    <div
      class="max-h-[92vh] w-full overflow-y-auto rounded-t-3xl bg-white p-5 shadow-2xl sm:max-w-xl sm:rounded-2xl sm:p-6"
    >
      <div class="mb-5 flex items-center justify-between">
        <h2 class="text-xl font-bold text-slate-900">
          {{ isEditing ? 'Uredi opravilo' : 'Dodaj opravilo' }}
        </h2>
        <button
          type="button"
          class="rounded-lg p-2 text-slate-500 hover:bg-slate-100"
          aria-label="Zapri"
          @click="emit('close')"
        >
          <ChoreIcon name="close" />
        </button>
      </div>

      <form class="space-y-4" @submit.prevent="handleSubmit">
        <label class="block text-sm font-medium text-slate-700">
          Naziv opravila
          <input
            v-model="title"
            type="text"
            maxlength="120"
            placeholder="npr. Zalivanje rož"
            required
            class="mt-1.5 h-11 w-full rounded-xl border border-slate-200 bg-white px-3.5 outline-none transition focus:border-teal-500 focus:ring-3 focus:ring-teal-500/10"
          />
        </label>

        <label class="block text-sm font-medium text-slate-700">
          Kratek opis <span class="font-normal text-slate-400">(neobvezno)</span>
          <input
            v-model="description"
            type="text"
            maxlength="250"
            placeholder="npr. Pult, štedilnik in korito"
            class="mt-1.5 h-11 w-full rounded-xl border border-slate-200 bg-white px-3.5 outline-none transition focus:border-teal-500 focus:ring-3 focus:ring-teal-500/10"
          />
        </label>

        <div v-if="!isEditing" class="grid gap-4 sm:grid-cols-2">
          <label class="block text-sm font-medium text-slate-700">
            Prvi zadolženi
            <select
              v-model.number="firstAssigneeId"
              class="mt-1.5 h-11 w-full rounded-xl border border-slate-200 bg-white px-3.5 outline-none focus:border-teal-500"
            >
              <option v-for="m in members" :key="m.id" :value="m.id">
                {{ m.name }}
              </option>
            </select>
          </label>

          <label class="block text-sm font-medium text-slate-700">
            Prvi rok
            <input
              v-model="startDate"
              type="date"
              required
              class="mt-1.5 h-11 w-full rounded-xl border border-slate-200 bg-white px-3.5 outline-none transition focus:border-teal-500 focus:ring-3 focus:ring-teal-500/10"
            />
          </label>
        </div>

        <label class="block text-sm font-medium text-slate-700">
          Ponavljanje
          <select
            v-model="recurrence"
            class="mt-1.5 h-11 w-full rounded-xl border border-slate-200 bg-white px-3.5 outline-none focus:border-teal-500"
          >
            <option value="daily">Dnevno</option>
            <option value="weekly">Tedensko</option>
            <option value="biweekly">Dvotedensko</option>
            <option value="monthly">Mesečno</option>
          </select>
        </label>

        <fieldset>
          <legend class="text-sm font-medium text-slate-700">Udeleženi člani v kroženju</legend>
          <div class="mt-2 grid grid-cols-2 gap-2">
            <label
              v-for="m in members"
              :key="m.id"
              class="flex cursor-pointer items-center gap-2.5 rounded-xl border border-slate-200 p-2.5 text-sm transition hover:border-teal-300"
              :class="selectedParticipantIds.includes(m.id) ? 'border-teal-500 bg-teal-50/40' : ''"
            >
              <input
                type="checkbox"
                class="accent-teal-600"
                :checked="selectedParticipantIds.includes(m.id)"
                @change="toggleParticipant(m.id)"
              />
              <span
                :class="m.color"
                class="inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-xs font-semibold text-white"
              >
                {{ m.initials }}
              </span>
              <span class="truncate font-medium">{{ m.name }}</span>
            </label>
          </div>
        </fieldset>

        <div class="rounded-xl bg-teal-50 p-3 text-sm text-teal-800">
          Zadolžitev bo ob vsakem intervalu samodejno prešla na naslednjega cimra.
        </div>

        <p v-if="error" class="rounded-xl bg-red-50 p-3 text-sm text-red-700">
          {{ error }}
        </p>

        <div class="flex gap-3 pt-1">
          <button
            type="button"
            class="inline-flex min-h-11 flex-1 items-center justify-center rounded-xl border border-slate-200 bg-white px-4 text-sm font-semibold text-slate-700 transition-colors hover:bg-slate-50"
            @click="emit('close')"
          >
            Prekliči
          </button>
          <button
            type="submit"
            :disabled="saving"
            class="inline-flex min-h-11 flex-1 items-center justify-center rounded-xl bg-teal-600 px-4 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-teal-700 disabled:opacity-50"
          >
            {{ saving ? 'Shranjevanje...' : isEditing ? 'Shrani spremembe' : 'Dodaj opravilo' }}
          </button>
        </div>
      </form>
    </div>
  </div>
</template>
