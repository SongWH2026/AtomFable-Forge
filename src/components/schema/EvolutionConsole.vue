<script setup lang="ts">
import { computed, inject, ref } from "vue";
import { pollRunUntilDone } from "../../api/factory";
import { buildIdeContextFromModels, triggerIdeEvolution } from "../../api/ide";
import { SCHEMA_CONTEXT_KEY } from "../../schema/context";

const props = withDefaults(
  defineProps<{
    nodeId: string;
    title?: string;
    requirementKey?: string;
    logKey?: string;
  }>(),
  {
    title: "自进化指令台",
    requirementKey: "ide_evolution_requirement",
    logKey: "ide_evolution_log",
  },
);

const schemaContext = inject(SCHEMA_CONTEXT_KEY);
if (!schemaContext) {
  throw new Error("EvolutionConsole must be used inside SchemaRenderer");
}
const ctx = schemaContext;

const running = ref(false);
const switchToProduct = ref(false);

const requirement = computed({
  get: () => String(ctx.getModel(props.requirementKey, "") ?? ""),
  set: (v: string) => ctx.setModel(props.requirementKey, v),
});

const logText = computed({
  get: () => String(ctx.getModel(props.logKey, "") ?? ""),
  set: (v: string) => ctx.setModel(props.logKey, v),
});

function appendLog(line: string) {
  const prev = logText.value;
  logText.value = prev ? `${prev}\n${line}` : line;
}

async function startEvolution() {
  const req = requirement.value.trim();
  if (!req || running.value) return;

  running.value = true;
  appendLog(`[${new Date().toLocaleTimeString()}] 启动赛博 CEO 流水线…`);

  try {
    const started = await triggerIdeEvolution(req, {
      asyncMode: true,
      switchToProduct: switchToProduct.value,
      ideContext: buildIdeContextFromModels(ctx.models),
    });

    if (!started.run_id) {
      appendLog(`完成 · status=${started.status}`);
      return;
    }

    const runId = started.run_id;
    ctx.setModel("ide_last_run_id", runId);
    appendLog(`run_id=${runId} · 轮询中…`);

    const finalRun = await pollRunUntilDone(runId, (run) => {
      const last = run.logs?.[run.logs.length - 1];
      if (last) {
        appendLog(`[${last.phase}] ${last.message}`);
      }
    });

    if (finalRun.status === "completed") {
      appendLog(
        `✓ 完成 · 模块 ${finalRun.module_id ?? "?"} · schema v${finalRun.schema_version ?? "?"}`,
      );
      appendLog("可点工具栏「全屏 · 进化产物」预览新界面");
    } else {
      appendLog(`✗ 失败: ${finalRun.last_error ?? "未知"}`);
    }
  } catch (e) {
    appendLog(`✗ ${e instanceof Error ? e.message : String(e)}`);
  } finally {
    running.value = false;
  }
}
</script>

<template>
  <div
    :data-node-id="nodeId"
    class="flex min-h-[200px] flex-col rounded-xl border border-indigo-500/25 bg-slate-950/50 overflow-hidden"
  >
    <div
      class="border-b border-slate-800/80 px-3 py-2 text-xs uppercase tracking-[0.2em] text-indigo-300/90"
    >
      {{ title }}
    </div>

    <div class="flex-1 flex flex-col gap-3 p-3 min-h-0">
      <label class="text-[10px] uppercase tracking-wider text-slate-500">
        大白话需求（CEO 指令）
      </label>
      <textarea
        v-model="requirement"
        rows="5"
        class="w-full rounded-lg bg-genesis-950 border border-slate-700 px-3 py-2 text-xs leading-relaxed resize-none"
        placeholder="描述你希望引擎在沙箱内进化出的能力…"
      />

      <label class="flex items-center gap-2 text-[10px] text-slate-500 cursor-pointer">
        <input v-model="switchToProduct" type="checkbox" class="rounded" />
        完成后自动全屏切换到进化产物
      </label>

      <button
        type="button"
        :disabled="running"
        class="rounded-lg px-4 py-2 text-xs font-medium bg-gradient-to-r from-indigo-500 to-cyan-500 text-slate-950 disabled:opacity-50"
        @click="startEvolution"
      >
        {{ running ? "流水线运行中…" : "启动进化" }}
      </button>

      <pre
        class="flex-1 min-h-0 overflow-y-auto rounded-lg border border-slate-800 bg-black/30 p-2 text-[10px] font-mono text-slate-400 whitespace-pre-wrap"
        >{{ logText }}</pre
      >
    </div>
  </div>
</template>
