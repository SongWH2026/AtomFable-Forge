<script setup lang="ts">
import { computed, inject, onUnmounted, ref, watch } from "vue";
import { getFactoryRun } from "../../api/factory";
import { SCHEMA_CONTEXT_KEY } from "../../schema/context";

const props = withDefaults(
  defineProps<{
    nodeId: string;
    title?: string;
    modelKey?: string;
    runIdModelKey?: string;
    pollIntervalMs?: number;
    maxLines?: number;
  }>(),
  {
    title: "流水线日志",
    modelKey: "ide_evolution_log",
    runIdModelKey: "ide_last_run_id",
    pollIntervalMs: 2000,
    maxLines: 120,
  },
);

const schemaContext = inject(SCHEMA_CONTEXT_KEY);
if (!schemaContext) {
  throw new Error("LogStream must be used inside SchemaRenderer");
}
const ctx = schemaContext;

const polling = ref(false);
let timer: ReturnType<typeof setInterval> | null = null;

const runId = computed(() =>
  String(ctx.getModel(props.runIdModelKey, "") ?? "").trim(),
);

const displayText = computed({
  get: () => String(ctx.getModel(props.modelKey, "") ?? ""),
  set: (v: string) => ctx.setModel(props.modelKey, v),
});

function formatRunLogs(
  logs: Array<{ phase?: string; message?: string; timestamp?: string }>,
): string {
  return logs
    .slice(-props.maxLines)
    .map((e) => {
      const t = e.timestamp ? e.timestamp.slice(11, 19) : "";
      return `[${t || "--"}][${e.phase ?? "?"}] ${e.message ?? ""}`;
    })
    .join("\n");
}

async function pollOnce() {
  const id = runId.value;
  if (!id) return;
  try {
    const run = await getFactoryRun(id);
    if (run.logs?.length) {
      displayText.value = formatRunLogs(run.logs);
    }
    if (run.status === "completed" || run.status === "failed") {
      stopPoll();
    }
  } catch {
    /* ignore transient errors while polling */
  }
}

function startPoll() {
  stopPoll();
  if (!runId.value) return;
  polling.value = true;
  void pollOnce();
  timer = setInterval(() => void pollOnce(), props.pollIntervalMs);
}

function stopPoll() {
  polling.value = false;
  if (timer) {
    clearInterval(timer);
    timer = null;
  }
}

watch(runId, (id) => {
  if (id) startPoll();
  else stopPoll();
});

onUnmounted(stopPoll);
</script>

<template>
  <div
    :data-node-id="nodeId"
    class="flex flex-col rounded-lg border border-slate-800 bg-black/25 overflow-hidden min-h-[120px]"
  >
    <div
      class="flex items-center justify-between border-b border-slate-800/80 px-2 py-1.5"
    >
      <span class="text-[10px] uppercase tracking-wider text-slate-500">{{
        title
      }}</span>
      <span
        v-if="polling"
        class="text-[10px] text-cyan-400/80 animate-pulse"
      >轮询中</span>
    </div>
    <pre
      class="flex-1 overflow-y-auto p-2 text-[10px] font-mono text-slate-400 whitespace-pre-wrap max-h-40"
      >{{ displayText || "（等待流水线启动）" }}</pre
    >
  </div>
</template>
