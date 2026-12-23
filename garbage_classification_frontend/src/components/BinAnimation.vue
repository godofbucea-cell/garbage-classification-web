<template>
  <section class="bin-animation-panel" aria-labelledby="bin-animation-title">
    <header class="bin-animation-header">
      <h3 id="bin-animation-title">投放模拟</h3>
      <p aria-live="polite">{{ statusText }}</p>
    </header>

    <div class="bin-grid">
      <article
        v-for="bin in bins"
        :key="bin.key"
        class="bin-item"
        :class="{ 'is-open': isOpen(bin.key) }"
        :style="{
          '--bin-color': bin.color,
          '--bin-light': bin.light,
          '--bin-dark': bin.dark,
        }"
      >
        <div class="bin-visual" aria-hidden="true">
          <div class="bin-glow"></div>
          <div class="bin-hinges"></div>
          <div class="bin-mouth"></div>
          <div class="bin-lid">
            <span class="bin-handle"></span>
          </div>
          <div class="bin-body">
            <span>{{ bin.short }}</span>
          </div>
          <span
            v-for="drop in dropsFor(bin.key)"
            :key="drop.id"
            class="bin-drop"
          ></span>
        </div>
        <strong>{{ bin.name }}</strong>
        <span class="bin-state">{{ isOpen(bin.key) ? '开启' : '关闭' }}</span>
      </article>
    </div>
  </section>
</template>

<script setup>
import { computed, onUnmounted, ref, watch } from 'vue'

const props = defineProps({
  categories: {
    type: Array,
    default: () => [],
  },
  active: {
    type: Boolean,
    default: false,
  },
  holdMs: {
    type: Number,
    default: 3000,
  },
})

const bins = [
  { key: 'harmful', name: '有害垃圾', short: '有害', color: '#dc3535', light: '#ec6b6b', dark: '#9f2020' },
  { key: 'recyclable', name: '可回收垃圾', short: '可回收', color: '#1e88e5', light: '#64b5f6', dark: '#1262aa' },
  { key: 'kitchen', name: '厨余垃圾', short: '厨余', color: '#389e43', light: '#70c879', dark: '#24702c' },
  { key: 'other', name: '其他垃圾', short: '其他', color: '#787878', light: '#a5a5a5', dark: '#505050' },
]

const categoryKeys = {
  有害垃圾: 'harmful',
  可回收垃圾: 'recyclable',
  厨余垃圾: 'kitchen',
  其他垃圾: 'other',
}

const openKeys = ref([])
const drops = ref([])
const holdUntil = new Map()
const dropTimers = new Set()
let expirationTimer = null
let dropSequence = 0

const getCategorySignature = (categories) => {
  const keys = categories
    .map((item) => categoryKeys[item?.class_name || item])
    .filter(Boolean)
  return [...new Set(keys)].sort().join('|')
}

const statusText = computed(() => {
  const names = bins
    .filter((bin) => openKeys.value.includes(bin.key))
    .map((bin) => bin.name)
  return names.length ? `当前开启：${names.join('、')}` : '全部关闭，等待识别'
})

const isOpen = (key) => openKeys.value.includes(key)
const dropsFor = (key) => drops.value.filter((drop) => drop.key === key)

const refreshOpenState = () => {
  if (expirationTimer) {
    window.clearTimeout(expirationTimer)
    expirationTimer = null
  }

  const now = Date.now()
  openKeys.value = bins
    .filter((bin) => (holdUntil.get(bin.key) || 0) > now)
    .map((bin) => bin.key)

  const nextExpiration = Math.min(
    ...openKeys.value.map((key) => holdUntil.get(key)),
    Number.POSITIVE_INFINITY,
  )
  if (Number.isFinite(nextExpiration)) {
    expirationTimer = window.setTimeout(refreshOpenState, Math.max(20, nextExpiration - now + 20))
  }
}

const closeAll = () => {
  holdUntil.clear()
  refreshOpenState()
}

const holdCategoriesOpen = (signature) => {
  if (!signature) {
    refreshOpenState()
    return
  }
  const expiresAt = Date.now() + props.holdMs
  signature.split('|').forEach((key) => holdUntil.set(key, expiresAt))
  refreshOpenState()
}

const dropItem = (categoryName) => {
  const key = categoryKeys[categoryName]
  if (!key) return

  holdUntil.set(key, Date.now() + props.holdMs)
  refreshOpenState()

  const id = ++dropSequence
  drops.value.push({ id, key })
  const timer = window.setTimeout(() => {
    drops.value = drops.value.filter((drop) => drop.id !== id)
    dropTimers.delete(timer)
  }, 950)
  dropTimers.add(timer)
}

watch(
  [() => props.categories, () => props.active],
  ([categories, active]) => {
    if (!active) {
      closeAll()
      return
    }
    holdCategoriesOpen(getCategorySignature(categories))
  },
  { immediate: true },
)

onUnmounted(() => {
  if (expirationTimer) window.clearTimeout(expirationTimer)
  dropTimers.forEach((timer) => window.clearTimeout(timer))
})

defineExpose({ closeAll, dropItem })
</script>

<style scoped>
.bin-animation-panel {
  min-height: 258px;
  margin: 1rem 0 0;
  padding: 0.9rem 1rem 1rem;
  overflow: hidden;
  border: 2px solid #c3cf03;
  border-radius: 12px;
  color: #e6ebb4;
  background: rgba(32, 40, 24, 0.96);
}

.bin-animation-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  min-height: 28px;
}

.bin-animation-header h3,
.bin-animation-header p {
  margin: 0;
}

.bin-animation-header h3 {
  font-family: "Microsoft YaHei", sans-serif;
  font-size: 1rem;
  font-weight: 700;
}

.bin-animation-header p {
  color: #b4be96;
  font-size: 0.82rem;
  text-align: right;
}

.bin-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 0.75rem;
}

.bin-item {
  min-width: 0;
  color: #d2d7b4;
  text-align: center;
}

.bin-visual {
  position: relative;
  width: min(100%, 146px);
  height: 154px;
  margin: 0 auto;
}

.bin-glow {
  position: absolute;
  inset: 20px 3px 2px;
  border-radius: 14px;
  background: var(--bin-color);
  opacity: 0;
  filter: blur(12px);
  transition: opacity 220ms ease;
}

.bin-item.is-open .bin-glow {
  opacity: 0.28;
}

.bin-mouth {
  position: absolute;
  z-index: 1;
  top: 48px;
  left: 50%;
  width: 78px;
  height: 22px;
  border-radius: 50%;
  background: #0c0c0c;
  opacity: 0.15;
  transform: translateX(-50%);
  transition: opacity 220ms ease;
}

.bin-item.is-open .bin-mouth {
  opacity: 0.94;
}

.bin-body {
  position: absolute;
  z-index: 2;
  top: 57px;
  left: 50%;
  display: grid;
  width: 92px;
  height: 89px;
  place-items: center;
  border: 2px solid var(--bin-dark);
  color: rgba(255, 255, 255, 0.9);
  background: linear-gradient(90deg, var(--bin-light), var(--bin-color) 48%, var(--bin-dark));
  clip-path: polygon(5% 0, 95% 0, 100% 91%, 50% 100%, 0 91%);
  transform: translateX(-50%);
}

.bin-body::after {
  position: absolute;
  top: 19px;
  right: 16px;
  left: 16px;
  height: 8px;
  border-radius: 3px;
  background: rgba(255, 255, 255, 0.18);
  content: "";
}

.bin-body span {
  position: relative;
  z-index: 1;
  font-family: "Microsoft YaHei", sans-serif;
  font-size: 0.82rem;
  font-weight: 700;
}

.bin-lid {
  position: absolute;
  z-index: 4;
  top: 42px;
  left: 50%;
  width: 108px;
  height: 18px;
  border: 2px solid var(--bin-dark);
  background: linear-gradient(180deg, var(--bin-light), var(--bin-dark));
  clip-path: polygon(8% 0, 92% 0, 100% 100%, 0 100%);
  transform: translateX(-50%);
  transform-origin: center bottom;
  transition: transform 260ms cubic-bezier(0.2, 0.75, 0.25, 1);
}

.bin-item.is-open .bin-lid {
  transform: translateX(-50%) translateY(-36px) scaleX(1.08) scaleY(0.72);
}

.bin-handle {
  position: absolute;
  top: -9px;
  left: 50%;
  width: 28px;
  height: 8px;
  border-radius: 4px;
  background: var(--bin-dark);
  transform: translateX(-50%);
}

.bin-hinges {
  position: absolute;
  z-index: 3;
  top: 18px;
  left: 50%;
  width: 72px;
  height: 45px;
  border-right: 3px solid var(--bin-dark);
  border-left: 3px solid var(--bin-dark);
  opacity: 0;
  transform: translateX(-50%) scaleY(0.25);
  transform-origin: center bottom;
  transition: opacity 120ms ease, transform 260ms ease;
}

.bin-item.is-open .bin-hinges {
  opacity: 1;
  transform: translateX(-50%) scaleY(1);
}

.bin-drop {
  position: absolute;
  z-index: 5;
  top: 4px;
  left: 50%;
  width: 14px;
  height: 14px;
  border-radius: 50%;
  background: var(--bin-color);
  box-shadow: 0 0 10px var(--bin-color);
  animation: bin-drop 900ms ease-in forwards;
}

.bin-item > strong,
.bin-state {
  display: block;
  font-family: "Microsoft YaHei", sans-serif;
}

.bin-item > strong {
  color: #d2d7b4;
  font-size: 0.82rem;
}

.bin-state {
  margin-top: 0.12rem;
  color: #a0a58c;
  font-size: 0.72rem;
}

.bin-item.is-open > strong {
  color: var(--bin-color);
}

.bin-item.is-open .bin-state {
  color: #50c85a;
}

@keyframes bin-drop {
  0% {
    opacity: 1;
    transform: translate(-50%, 0) scale(1);
  }
  72% {
    opacity: 1;
  }
  100% {
    opacity: 0;
    transform: translate(-50%, 76px) scale(0.65);
  }
}

@media (max-width: 767px) {
  .bin-animation-panel {
    margin-top: 1rem;
  }

  .bin-animation-header {
    align-items: flex-start;
    flex-direction: column;
    gap: 0.25rem;
  }

  .bin-animation-header p {
    text-align: left;
  }

  .bin-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (prefers-reduced-motion: reduce) {
  .bin-glow,
  .bin-lid,
  .bin-hinges {
    transition: none;
  }

  .bin-drop {
    display: none;
  }
}
</style>
