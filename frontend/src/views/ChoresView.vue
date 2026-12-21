<script setup>
import { computed, onMounted, ref } from 'vue'
import { choresApi, formatDueDateSl, formatShortDateSl } from '../api/chores'
import ChoreCard from '../components/chores/ChoreCard.vue'
import ChoreIcon from '../components/chores/ChoreIcon.vue'
import ChoreModal from '../components/chores/ChoreModal.vue'
import SwapModal from '../components/chores/SwapModal.vue'

const emit = defineEmits(['notify', 'context-loaded'])

const loading = ref(true)
const saving = ref(false)
const error = ref('')
const filterTab = ref('all')

const context = ref({ current_user: null, household: null, members: [], debug: false })
const chores = ref([])
const historyData = ref({ total_completed: 0, stats: [], history: [] })
const reminders = ref([])
const pendingSwaps = ref([])

const showChoreModal = ref(false)
const editingChore = ref(null)
const swapChore = ref(null)

const currentUserId = computed(() => context.value.current_user?.id || null)

const myChoresCount = computed(
  () => chores.value.filter((c) => c.current_assignment?.is_mine).length,
)

const visibleChores = computed(() => {
  if (filterTab.value === 'mine') {
    return chores.value.filter((c) => c.current_assignment?.is_mine)
  }
  return chores.value
})

const myReminders = computed(() =>
  reminders.value.filter((r) => r.assigned_to?.id === currentUserId.value),
)

const incomingSwaps = computed(() =>
  pendingSwaps.value.filter((s) => s.target_user?.id === currentUserId.value),
)

async function loadAll() {
  loading.value = true
  error.value = ''
  try {
    const [ctx, choreList, hist, rems, swaps] = await Promise.all([
      choresApi.getContext(),
      choresApi.listChores(),
      choresApi.getHistory(),
      choresApi.getReminders(),
      choresApi.listSwaps('pending'),
    ])
    context.value = ctx
    chores.value = choreList
    historyData.value = hist
    reminders.value = rems
    pendingSwaps.value = swaps
    emit('context-loaded', ctx)
  } catch (err) {
    error.value = err.message || 'Napaka pri nalaganju opravil.'
  } finally {
    loading.value = false
  }
}

function openCreateModal() {
  editingChore.value = null
  showChoreModal.value = true
}

function openEditModal(chore) {
  editingChore.value = chore
  showChoreModal.value = true
}

async function handleSaveChore(payload) {
  saving.value = true
  try {
    if (editingChore.value) {
      await choresApi.updateChore(editingChore.value.id, payload)
      emit('notify', 'Opravilo je bilo posodobljeno.')
    } else {
      await choresApi.createChore(payload)
      emit('notify', 'Opravilo je dodano v urnik.')
    }
    showChoreModal.value = false
    editingChore.value = null
    await loadAll()
  } catch (err) {
    error.value = err.message
  } finally {
    saving.value = false
  }
}

async function handleComplete(assignmentId) {
  saving.value = true
  try {
    const res = await choresApi.completeAssignment(assignmentId)
    const nextName = res.next_assignment?.assigned_to?.name
    emit(
      'notify',
      nextName
        ? `Opravilo je označeno kot opravljeno. Naslednjič je na vrsti ${nextName}.`
        : 'Opravilo je označeno kot opravljeno.',
    )
    await loadAll()
  } catch (err) {
    error.value = err.message
  } finally {
    saving.value = false
  }
}

async function handleDeactivate(chore) {
  if (!window.confirm(`Ali res želiš odstraniti opravilo "${chore.title}" iz aktivnega urnika? Zgodovina opravljenih izmen ostane ohranjena.`)) {
    return
  }
  saving.value = true
  try {
    await choresApi.deactivateChore(chore.id)
    emit('notify', 'Opravilo je deaktivirano (zgodovina je ohranjena).')
    await loadAll()
  } catch (err) {
    error.value = err.message
  } finally {
    saving.value = false
  }
}

async function handleSendSwap({ assignmentId, targetUserId, message }) {
  saving.value = true
  try {
    await choresApi.createSwapRequest(assignmentId, targetUserId, message)
    swapChore.value = null
    emit('notify', 'Prošnja za zamenjavo termina je bila poslana.')
    await loadAll()
  } catch (err) {
    error.value = err.message
  } finally {
    saving.value = false
  }
}

async function handleRespondSwap(swapId, action) {
  saving.value = true
  try {
    await choresApi.respondSwapRequest(swapId, action)
    emit(
      'notify',
      action === 'accept'
        ? 'Zamenjava termina je potrjena (krožni red ostaja nespremenjen).'
        : 'Prošnja za zamenjavo je zavrnjena.',
    )
    await loadAll()
  } catch (err) {
    error.value = err.message
  } finally {
    saving.value = false
  }
}

defineExpose({ loadAll })
onMounted(loadAll)
</script>

<template>
  <div>
    <!-- Glava strani (po Figmi 12-opravila.png) -->
    <div class="mb-6 flex flex-wrap items-start justify-between gap-4">
      <div>
        <h1 class="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
          Gospodinjska opravila
        </h1>
        <p class="mt-1 text-sm text-slate-500">Tedenski urnik in pravična rotacija nalog.</p>
      </div>
      <button
        type="button"
        class="inline-flex min-h-11 items-center justify-center gap-2 rounded-xl bg-teal-600 px-4 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-teal-700"
        @click="openCreateModal"
      >
        <ChoreIcon name="plus" :size="18" />
        Dodaj opravilo
      </button>
    </div>

    <!-- Napaka -->
    <div v-if="error" class="mb-4 rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
      {{ error }}
    </div>

    <!-- Opomnik za opravila v naslednjih 24 urah (UZ-13) -->
    <div
      v-for="rem in myReminders"
      :key="rem.id"
      class="mb-4 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800"
    >
      <b>Opomnik:</b> {{ rem.chore_title }} te čaka ({{ formatDueDateSl(rem.due_at) }}).
    </div>

    <!-- Prejete prošnje za zamenjavo termina (UZ-13) -->
    <div
      v-for="swap in incomingSwaps"
      :key="swap.id"
      class="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-teal-200 bg-teal-50/70 p-4 text-sm text-teal-900"
    >
      <div>
        <b>Prošnja za zamenjavo:</b>
        {{ swap.requested_by?.name }} prosi za prevzem opravila
        <b>{{ swap.chore_title }}</b> ({{ formatDueDateSl(swap.assignment_due_at) }}).
        <span v-if="swap.message" class="ml-1 text-teal-700">“{{ swap.message }}”</span>
      </div>
      <div class="flex gap-2">
        <button
          type="button"
          class="rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          @click="handleRespondSwap(swap.id, 'reject')"
        >
          Zavrni
        </button>
        <button
          type="button"
          class="rounded-xl bg-teal-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-teal-700"
          @click="handleRespondSwap(swap.id, 'accept')"
        >
          Potrdi zamenjavo
        </button>
      </div>
    </div>

    <!-- Preklop Skupni urnik / Moja opravila (UZ-10) -->
    <div class="mb-5 flex w-full rounded-xl bg-slate-100 p-1 sm:w-fit">
      <button
        type="button"
        class="flex-1 rounded-lg px-5 py-2 text-sm font-semibold transition sm:flex-none"
        :class="filterTab === 'all' ? 'bg-white text-teal-700 shadow-sm' : 'text-slate-500'"
        @click="filterTab = 'all'"
      >
        Skupni urnik ({{ chores.length }})
      </button>
      <button
        type="button"
        class="flex-1 rounded-lg px-5 py-2 text-sm font-semibold transition sm:flex-none"
        :class="filterTab === 'mine' ? 'bg-white text-teal-700 shadow-sm' : 'text-slate-500'"
        @click="filterTab = 'mine'"
      >
        Moja opravila ({{ myChoresCount }})
      </button>
    </div>

    <!-- Seznam aktivnih opravil -->
    <div v-if="loading" class="rounded-2xl border border-slate-200/80 bg-white p-8 text-center text-sm text-slate-500">
      Nalaganje urnika opravil ...
    </div>

    <div
      v-else-if="!visibleChores.length"
      class="rounded-2xl border border-slate-200/80 bg-white p-8 text-center text-sm text-slate-500"
    >
      {{
        filterTab === 'mine'
          ? 'Trenutno nimaš nobenega dodeljenega opravila.'
          : 'V gospodinjstvu še ni dodanih opravil. Klikni "Dodaj opravilo" za začetek.'
      }}
    </div>

    <div v-else class="grid gap-4 lg:grid-cols-2">
      <ChoreCard
        v-for="chore in visibleChores"
        :key="chore.id"
        :chore="chore"
        :busy="saving"
        @complete="handleComplete"
        @edit="openEditModal"
        @deactivate="handleDeactivate"
        @swap="(c) => (swapChore = c)"
      />
    </div>

    <!-- Zgodovina opravljenih + Statistika pravičnosti (UZ-12) -->
    <div class="mt-8 grid gap-6 xl:grid-cols-[1.4fr_.8fr]">
      <div>
        <h2 class="mb-3 font-bold text-slate-900">Zgodovina opravljenih</h2>
        <div class="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-[0_2px_10px_rgba(15,23,42,.035)]">
          <div v-if="!historyData.history.length" class="py-4 text-center text-sm text-slate-400">
            Še ni opravljenih opravil.
          </div>
          <div v-else class="divide-y divide-slate-100">
            <div
              v-for="item in historyData.history"
              :key="item.id"
              class="flex items-center gap-3 py-3 first:pt-1 last:pb-1"
            >
              <span class="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-emerald-50 text-emerald-600">
                <ChoreIcon name="check" :size="18" />
              </span>
              <div class="min-w-0 flex-1">
                <p class="truncate text-sm font-semibold text-slate-900">{{ item.chore_title }}</p>
                <p class="text-xs text-slate-500">
                  {{ item.completed_by?.name || item.assigned_to?.name }} ·
                  {{ formatShortDateSl(item.completed_at) }}
                </p>
              </div>
              <span class="text-xs font-semibold text-emerald-600">Opravljeno</span>
            </div>
          </div>
        </div>
      </div>

      <div>
        <h2 class="mb-3 font-bold text-slate-900">Pravičnost po članih</h2>
        <div class="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-[0_2px_10px_rgba(15,23,42,.035)]">
          <p class="mb-4 text-xs text-slate-500">
            Skupno opravljenih nalog: <b>{{ historyData.total_completed }}</b>
          </p>
          <div class="space-y-3.5">
            <div v-for="row in historyData.stats" :key="row.member.id">
              <div class="mb-1.5 flex items-center justify-between text-sm">
                <div class="flex items-center gap-2">
                  <span
                    :class="row.member.color"
                    class="inline-flex h-6 w-6 items-center justify-center rounded-full text-[11px] font-semibold text-white"
                  >
                    {{ row.member.initials }}
                  </span>
                  <span class="font-medium text-slate-800">{{ row.member.name }}</span>
                </div>
                <span class="text-xs font-semibold text-slate-600">
                  {{ row.completed_count }} ({{ row.share_percent }} %)
                </span>
              </div>
              <div class="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                <div
                  class="h-full rounded-full bg-teal-600 transition-all"
                  :style="{ width: `${row.share_percent}%` }"
                />
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- Modal: Dodaj / uredi opravilo (13-dodaj-opravilo.png) -->
    <ChoreModal
      v-if="showChoreModal"
      :members="context.members"
      :editing-chore="editingChore"
      :saving="saving"
      @close="showChoreModal = false"
      @save="handleSaveChore"
    />

    <!-- Modal: Zamenjava termina (UZ-13) -->
    <SwapModal
      v-if="swapChore && currentUserId"
      :chore="swapChore"
      :members="context.members"
      :current-user-id="currentUserId"
      :saving="saving"
      @close="swapChore = null"
      @submit="handleSendSwap"
    />
  </div>
</template>
