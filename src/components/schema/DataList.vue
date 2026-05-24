<script setup lang="ts">
import { computed } from "vue";
import type { EventBinding, SchemaEventName } from "../../schema/types";

export interface DataListItem {
  id: string;
  title: string;
  subtitle?: string;
  value?: string | number;
  meta?: string;
  badge?: string;
}

const props = withDefaults(
  defineProps<{
    nodeId: string;
    items: DataListItem[];
    emptyText?: string;
    selectable?: boolean;
    dense?: boolean;
    eventBinding?: EventBinding;
    eventName?: SchemaEventName;
  }>(),
  {
    items: () => [],
    emptyText: "暂无数据",
    selectable: true,
    dense: false,
    eventName: "select",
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

const rowPadding = computed(() => (props.dense ? "py-2 px-3" : "py-3 px-4"));

function handleSelect(item: DataListItem) {
  if (!props.selectable || !props.eventBinding) {
    return;
  }
  emit("schemaEvent", {
    event: props.eventName,
    binding: props.eventBinding,
    extra: {
      itemId: item.id,
      title: item.title,
      value: item.value,
    },
  });
}
</script>

<template>
  <div :data-node-id="nodeId" class="w-full">
    <ul
      v-if="items.length > 0"
      class="divide-y divide-slate-800/80 rounded-xl overflow-hidden"
    >
      <li
        v-for="item in items"
        :key="item.id"
        class="group relative transition-colors duration-200"
        :class="[
          rowPadding,
          selectable
            ? 'cursor-pointer hover:bg-cyan-500/5 hover:pl-5'
            : 'cursor-default',
        ]"
        @click="handleSelect(item)"
      >
        <div
          class="absolute left-0 top-0 h-full w-0.5 bg-gradient-to-b from-cyan-400 to-indigo-500 opacity-0 transition-opacity group-hover:opacity-100"
        />
        <div class="flex items-start justify-between gap-4">
          <div class="min-w-0 flex-1">
            <p class="font-medium text-slate-100 truncate">{{ item.title }}</p>
            <p
              v-if="item.subtitle"
              class="mt-0.5 text-sm text-genesis-muted truncate"
            >
              {{ item.subtitle }}
            </p>
            <p v-if="item.meta" class="mt-1 text-xs text-slate-500">
              {{ item.meta }}
            </p>
          </div>
          <div class="flex flex-col items-end gap-1 shrink-0">
            <span
              v-if="item.badge"
              class="rounded-full border border-cyan-500/30 bg-cyan-500/10 px-2 py-0.5 text-[10px] uppercase tracking-wider text-cyan-300"
            >
              {{ item.badge }}
            </span>
            <span
              v-if="item.value !== undefined"
              class="font-mono text-sm text-cyan-300"
            >
              {{ item.value }}
            </span>
          </div>
        </div>
      </li>
    </ul>
    <div
      v-else
      class="rounded-xl border border-dashed border-slate-700/80 py-12 text-center text-sm text-genesis-muted"
    >
      {{ emptyText }}
    </div>
  </div>
</template>
