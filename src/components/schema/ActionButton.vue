<script setup lang="ts">
import { computed } from "vue";
import type { EventBinding, SchemaEventName } from "../../schema/types";

const props = withDefaults(
  defineProps<{
    nodeId: string;
    label: string;
    variant?: "primary" | "ghost" | "danger" | "neon";
    size?: "sm" | "md" | "lg";
    disabled?: boolean;
    icon?: string;
    fullWidth?: boolean;
    eventBinding?: EventBinding;
    eventName?: SchemaEventName;
  }>(),
  {
    variant: "primary",
    size: "md",
    disabled: false,
    eventName: "click",
  },
);

const emit = defineEmits<{
  schemaEvent: [
    payload: {
      event: SchemaEventName;
      binding: EventBinding;
      extra?: Record<string, unknown>;
    },
  ];
}>();

const sizeClass = computed(() => {
  const map = {
    sm: "px-3 py-1.5 text-xs",
    md: "px-5 py-2.5 text-sm",
    lg: "px-6 py-3 text-base",
  } as const;
  return map[props.size];
});

const variantClass = computed(() => {
  const map = {
    primary:
      "bg-gradient-to-r from-cyan-500 via-sky-500 to-indigo-500 text-slate-950 hover:shadow-[0_0_28px_rgba(34,211,238,0.55)] hover:-translate-y-0.5",
    ghost:
      "bg-slate-900/50 text-cyan-200 border border-cyan-500/30 hover:bg-cyan-500/10 hover:border-cyan-400/60",
    danger:
      "bg-gradient-to-r from-rose-600 to-orange-500 text-white hover:shadow-[0_0_24px_rgba(244,63,94,0.45)]",
    neon:
      "bg-slate-950 text-cyan-300 border border-cyan-400/50 shadow-[inset_0_0_20px_rgba(34,211,238,0.15)] hover:shadow-[0_0_30px_rgba(34,211,238,0.35)]",
  } as const;
  return map[props.variant];
});

function handleClick() {
  if (props.disabled || !props.eventBinding) {
    return;
  }
  emit("schemaEvent", {
    event: props.eventName,
    binding: props.eventBinding,
    extra: { label: props.label },
  });
}
</script>

<template>
  <button
    type="button"
    :data-node-id="nodeId"
    :disabled="disabled"
    class="group relative inline-flex items-center justify-center gap-2 overflow-hidden rounded-xl font-medium transition-all duration-300 active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-40"
    :class="[sizeClass, variantClass, fullWidth ? 'w-full' : '']"
    @click="handleClick"
  >
    <span
      class="pointer-events-none absolute inset-0 opacity-0 transition-opacity duration-300 group-hover:opacity-100 bg-[radial-gradient(circle_at_50%_0%,rgba(255,255,255,0.28),transparent_55%)]"
    />
    <span v-if="icon" class="relative z-10 text-base">{{ icon }}</span>
    <span class="relative z-10 tracking-wide">{{ label }}</span>
  </button>
</template>
