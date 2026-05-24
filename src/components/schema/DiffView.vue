<script setup lang="ts">
import { computed, inject, ref, watch } from "vue";
import { fetchRunDiff } from "../../api/factory";
import { SCHEMA_CONTEXT_KEY } from "../../schema/context";

const props = withDefaults(
  defineProps<{
    nodeId: string;
    title?: string;
    runIdModelKey?: string;
    diffModelKey?: string;
    defaultTab?: "module" | "ui";
  }>(),
  {
    title: "进化 Diff",
    runIdModelKey: "ide_last_run_id",
    diffModelKey: "ide_diff_summary",
    defaultTab: "module",
  },
);

const schemaContext = inject(SCHEMA_CONTEXT_KEY);
if (!schemaContext) {
  throw new Error("DiffView must be used inside SchemaRenderer");
}
const ctx = schemaContext;

const tab = ref<"module" | "ui">(props.defaultTab);
const loading = ref(false);
const moduleDiff = ref("");
const uiDiff = ref("");

const runId = computed(() =>
  String(ctx.getModel(props.runIdModelKey, "") ?? "").trim(),
);

const activeDiff = computed(() =>
  tab.value === "module" ? moduleDiff.value : uiDiff.value,
);

async function loadDiff() {
  const id = runId.value;
  if (!id) {
    moduleDiff.value = "";
    uiDiff.value = "";
    return;
  }
  loading.value = true;
  try {
    const data = await fetchRunDiff(id);
    moduleDiff.value = data.module_diff || "（无模块 diff）";
    uiDiff.value = data.ui_schema_diff || "（无 UI diff）";
    const summary = [
      `pre: ${data.pre_snapshot_id ?? "—"}`,
      `post: ${data.post_snapshot_id ?? "—"}`,
      data.has_module_change ? "module: 有变更" : "module: 无变更",
      data.has_ui_change ? "ui: 有变更" : "ui: 无变更",
    ].join(" · ");
    ctx.setModel(props.diffModelKey, summary);
  } catch (e) {
    moduleDiff.value = `加载 diff 失败: ${e instanceof Error ? e.message : String(e)}`;
    uiDiff.value = "";
  } finally {
    loading.value = false;
  }
}

watch(runId, () => void loadDiff(), { immediate: true });
</script>

<template>
  <div
    :data-node-id="nodeId"
    class="flex flex-col rounded-lg border border-amber-500/20 bg-slate-950/40 overflow-hidden min-h-[140px]"
  >
    <div
      class="flex items-center justify-between border-b border-slate-800/80 px-2 py-1.5 gap-2"
    >
      <span class="text-[10px] uppercase tracking-wider text-amber-300/80">{{
        title
      }}</span>
      <div class="flex gap-1">
        <button
          type="button"
          class="px-2 py-0.5 text-[10px] rounded"
          :class="
            tab === 'module'
              ? 'bg-amber-500/20 text-amber-200'
              : 'text-slate-500 hover:text-slate-300'
          "
          @click="tab = 'module'"
        >
          module.py
        </button>
        <button
          type="button"
          class="px-2 py-0.5 text-[10px] rounded"
          :class="
            tab === 'ui'
              ? 'bg-amber-500/20 text-amber-200'
              : 'text-slate-500 hover:text-slate-300'
          "
          @click="tab = 'ui'"
        >
          UI Schema
        </button>
        <button
          type="button"
          class="px-2 py-0.5 text-[10px] text-slate-500 hover:text-cyan-300"
          :disabled="loading || !runId"
          @click="loadDiff"
        >
          ⟳
        </button>
      </div>
    </div>
    <pre
      class="flex-1 overflow-auto p-2 text-[10px] font-mono text-slate-400 whitespace-pre max-h-48"
      >{{ loading ? "加载中…" : activeDiff || "完成一次进化后显示 diff" }}</pre
    >
  </div>
</template>
