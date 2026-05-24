<script setup lang="ts">
import { computed } from "vue";

const props = withDefaults(
  defineProps<{
    nodeId: string;
    title?: string;
    subtitle?: string;
    layout?: "flex" | "grid";
    direction?: "row" | "column";
    gap?: "none" | "sm" | "md" | "lg";
    columns?: number;
    padding?: "none" | "sm" | "md" | "lg";
    variant?: "panel" | "glass" | "outline";
    className?: string;
  }>(),
  {
    layout: "flex",
    direction: "column",
    gap: "md",
    columns: 2,
    padding: "md",
    variant: "glass",
  },
);

const gapClass = computed(() => {
  const map = {
    none: "gap-0",
    sm: "gap-2",
    md: "gap-4",
    lg: "gap-6",
  } as const;
  return map[props.gap];
});

const paddingClass = computed(() => {
  const map = {
    none: "p-0",
    sm: "p-3",
    md: "p-5",
    lg: "p-8",
  } as const;
  return map[props.padding];
});

const variantClass = computed(() => {
  const map = {
    panel: "bg-genesis-900/90 border-slate-800",
    glass:
      "bg-slate-900/40 border-cyan-500/20 backdrop-blur-xl shadow-[0_0_40px_rgba(34,211,238,0.08)]",
    outline: "bg-transparent border-slate-700/80",
  } as const;
  return map[props.variant];
});

const layoutClass = computed(() => {
  if (props.layout === "grid") {
    return "grid w-full";
  }
  return props.direction === "row" ? "flex flex-row flex-wrap" : "flex flex-col";
});

const gridStyle = computed(() => {
  if (props.layout !== "grid") {
    return undefined;
  }
  const cols = Math.min(Math.max(props.columns, 1), 4);
  return {
    gridTemplateColumns: `repeat(${cols}, minmax(0, 1fr))`,
  };
});
</script>

<template>
  <section
    :data-node-id="nodeId"
    class="rounded-2xl border transition-all duration-300"
    :class="[variantClass, paddingClass, layoutClass, gapClass, className]"
  >
    <header
      v-if="title || subtitle"
      class="mb-4 flex items-end justify-between border-b border-slate-800/80 pb-3"
    >
      <div>
        <h2
          v-if="title"
          class="text-lg font-semibold tracking-wide text-transparent bg-clip-text bg-gradient-to-r from-cyan-300 via-sky-200 to-indigo-300"
        >
          {{ title }}
        </h2>
        <p v-if="subtitle" class="mt-1 text-sm text-genesis-muted">
          {{ subtitle }}
        </p>
      </div>
      <div
        class="h-2 w-2 rounded-full bg-cyan-400 shadow-[0_0_12px_rgba(34,211,238,0.9)] animate-pulse"
      />
    </header>
    <div :class="[layoutClass, gapClass, 'w-full']" :style="gridStyle">
      <slot />
    </div>
  </section>
</template>
