<script setup>
import { ref } from 'vue'
import { choresApi } from './api/chores'
import ChoreIcon from './components/chores/ChoreIcon.vue'
import ChoresView from './views/ChoresView.vue'

const navItems = [
  { id: 'home', label: 'Domov', icon: 'home' },
  { id: 'expenses', label: 'Stroški', icon: 'wallet' },
  { id: 'chores', label: 'Opravila', icon: 'check' },
  { id: 'shopping', label: 'Nakupi', icon: 'cart' },
  { id: 'board', label: 'Oglasna deska', icon: 'bell' },
]

const activePage = ref('chores')
const toast = ref('')
const choresViewRef = ref(null)
const ctx = ref({
  current_user: { name: 'Zala', full_name: 'Zala Kovač', initials: 'Z', color: 'bg-teal-600' },
  household: { name: 'Stanovanje 12' },
  members: [],
  debug: false,
})

let toastTimer = null
function notify(message) {
  toast.value = message
  if (toastTimer) window.clearTimeout(toastTimer)
  toastTimer = window.setTimeout(() => {
    toast.value = ''
  }, 3000)
}

function handleContextLoaded(newCtx) {
  if (newCtx) ctx.value = newCtx
}

async function switchDemoUser(event) {
  const username = event.target.value
  if (!username) return
  try {
    await choresApi.devSwitchUser(username)
    await choresViewRef.value?.loadAll()
    notify(`Preklopljeno na uporabnika ${username}.`)
  } catch (err) {
    notify(err.message)
  }
}
</script>

<template>
  <div class="min-h-screen bg-slate-50 text-slate-800">
    <!-- Toast -->
    <div
      v-if="toast"
      class="fixed left-1/2 top-4 z-[70] flex -translate-x-1/2 items-center gap-2 rounded-xl bg-slate-900 px-4 py-3 text-sm font-medium text-white shadow-xl"
    >
      <span class="flex h-5 w-5 items-center justify-center rounded-full bg-teal-500">
        <ChoreIcon name="check" :size="14" />
      </span>
      {{ toast }}
    </div>

    <!-- Stranski meni (desktop) -->
    <aside
      class="fixed inset-y-0 left-0 z-30 hidden w-64 flex-col border-r border-slate-200 bg-white p-5 lg:flex"
    >
      <div class="flex items-center gap-2.5">
        <span class="grid h-9 w-9 place-items-center rounded-xl bg-teal-600 text-white">
          <ChoreIcon name="house" :size="21" />
        </span>
        <span class="text-xl font-extrabold tracking-tight text-slate-900">
          Cimer<span class="text-teal-600">KO</span>
        </span>
      </div>

      <div class="mt-8 rounded-xl bg-slate-50 p-3">
        <p class="text-xs font-medium text-slate-500">Gospodinjstvo</p>
        <div class="mt-1 flex items-center justify-between">
          <b class="text-sm">{{ ctx.household?.name || 'Stanovanje 12' }}</b>
          <ChoreIcon name="chevron" :size="17" class="text-slate-400" />
        </div>
      </div>

      <nav class="mt-6 space-y-1">
        <button
          v-for="item in navItems"
          :key="item.id"
          type="button"
          class="flex w-full items-center gap-3 rounded-xl px-3 py-3 text-sm font-semibold transition"
          :class="
            activePage === item.id
              ? 'bg-teal-50 text-teal-700'
              : 'text-slate-600 hover:bg-slate-50'
          "
          @click="activePage = item.id"
        >
          <ChoreIcon :name="item.icon" />
          {{ item.label }}
        </button>
      </nav>

      <div class="mt-auto space-y-1">
        <div v-if="ctx.current_user" class="mt-3 flex items-center gap-3 border-t border-slate-100 pt-4">
          <span
            :class="ctx.current_user.color"
            class="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-sm font-semibold text-white"
          >
            {{ ctx.current_user.initials }}
          </span>
          <div class="min-w-0">
            <b class="block truncate text-sm">{{ ctx.current_user.full_name }}</b>
            <span class="text-xs text-slate-500">Član gospodinjstva</span>
          </div>
        </div>
      </div>
    </aside>

    <!-- Zgornja vrstica -->
    <header
      class="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-slate-200/80 bg-white/90 px-4 backdrop-blur lg:ml-64 lg:px-8"
    >
      <div class="flex items-center gap-2.5 lg:hidden">
        <span class="grid h-9 w-9 place-items-center rounded-xl bg-teal-600 text-white">
          <ChoreIcon name="house" :size="20" />
        </span>
        <span class="text-xl font-extrabold tracking-tight text-slate-900">
          Cimer<span class="text-teal-600">KO</span>
        </span>
      </div>
      <div class="hidden lg:block">
        <p class="text-xs text-slate-500">{{ ctx.household?.name || 'Stanovanje 12' }}</p>
        <b>{{ navItems.find((x) => x.id === activePage)?.label }}</b>
      </div>

      <div class="flex items-center gap-3">
        <!-- Lokalni dev preklopnik med cimri (samo pri DEBUG=1) -->
        <select
          v-if="ctx.debug && ctx.members?.length"
          aria-label="Testni preklop uporabnika"
          :value="ctx.current_user?.username"
          class="h-9 rounded-lg border border-slate-200 bg-slate-50 px-2.5 text-xs font-medium text-slate-700"
          @change="switchDemoUser"
        >
          <option v-for="m in ctx.members" :key="m.id" :value="m.username">
            Testiraj kot: {{ m.name }}
          </option>
        </select>

        <div v-if="ctx.current_user" class="flex items-center gap-2">
          <span class="hidden text-right sm:block">
            <b class="block text-sm">{{ ctx.current_user.name }}</b>
            <span class="block text-xs text-slate-500">{{ ctx.household?.name }}</span>
          </span>
          <span
            :class="ctx.current_user.color"
            class="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-sm font-semibold text-white"
          >
            {{ ctx.current_user.initials }}
          </span>
        </div>
      </div>
    </header>

    <!-- Glavna vsebina -->
    <main class="mx-auto max-w-6xl px-4 pb-28 pt-6 lg:ml-64 lg:px-8 lg:pb-12 lg:pt-8">
      <ChoresView
        v-if="activePage === 'chores'"
        ref="choresViewRef"
        @notify="notify"
        @context-loaded="handleContextLoaded"
      />
      <div
        v-else
        class="rounded-2xl border border-slate-200/80 bg-white p-8 text-center text-slate-500"
      >
        <p class="font-semibold text-slate-800">
          Modul "{{ navItems.find((x) => x.id === activePage)?.label }}" je v izdelavi pri drugih članih ekipe.
        </p>
        <button
          type="button"
          class="mt-4 inline-flex min-h-11 items-center justify-center rounded-xl bg-teal-600 px-4 text-sm font-semibold text-white hover:bg-teal-700"
          @click="activePage = 'chores'"
        >
          Nazaj na Gospodinjska opravila
        </button>
      </div>
    </main>

    <!-- Mobilna spodnja navigacija -->
    <nav
      class="fixed inset-x-0 bottom-0 z-30 grid grid-cols-5 border-t border-slate-200 bg-white px-1 pb-[max(.4rem,env(safe-area-inset-bottom))] pt-1.5 shadow-[0_-4px_18px_rgba(15,23,42,.06)] lg:hidden"
    >
      <button
        v-for="item in navItems"
        :key="item.id"
        type="button"
        class="flex min-h-14 flex-col items-center justify-center gap-1 rounded-lg text-[10px] font-semibold"
        :class="activePage === item.id ? 'text-teal-700' : 'text-slate-500'"
        @click="activePage = item.id"
      >
        <ChoreIcon :name="item.icon" :size="21" />
        <span class="max-w-full truncate">{{ item.label }}</span>
      </button>
    </nav>
  </div>
</template>
