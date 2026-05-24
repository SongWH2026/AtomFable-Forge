<script setup lang="ts">
import { onMounted, onUnmounted, ref } from "vue";
import SchemaRenderer from "./components/SchemaRenderer.vue";
import {
  getFactoryConfig,
  getSchemaVersion,
  pollRunUntilDone,
  reloadSchemaIfChanged,
  setFactoryConfig,
  startFactoryRun,
} from "./api/factory";
import { getEngineShell } from "./api/ide";
import type { UISchemaDocument } from "./schema/types";

const rendererRef = ref<InstanceType<typeof SchemaRenderer> | null>(null);
const drawerOpen = ref(false);
const shellMode = ref<"ide" | "product">("ide");
const requirement = ref(
  "做一个赛博风格的进化计算器，支持加减乘除，并能在界面上调用后端 API",
);
const provider = ref("mock");
const apiKey = ref("");
const model = ref("");
const factoryRunning = ref(false);
const factoryStatus = ref("");
const factoryLogs = ref<string[]>([]);
const schemaVersion = ref(0);
let versionPollTimer: ReturnType<typeof setInterval> | null = null;

async function refreshSchemaFromServer() {
  const result = await reloadSchemaIfChanged(schemaVersion.value);
  schemaVersion.value = result.version;
  if (result.changed && result.schema) {
    const doc = result.schema as UISchemaDocument;
    shellMode.value = doc.shellMode ?? shellMode.value;
    rendererRef.value?.applySchema(doc);
  }
}

async function loadShellStatus() {
  try {
    const st = await getEngineShell();
    shellMode.value = st.mode === "product" ? "product" : "ide";
    schemaVersion.value = st.schemaVersion;
  } catch {
    /* backend warming */
  }
}

async function loadConfig() {
  const cfg = await getFactoryConfig();
  provider.value = cfg.provider;
  model.value = cfg.model || "";
}

async function saveConfig() {
  await setFactoryConfig({
    provider: provider.value,
    api_key: apiKey.value,
    model: model.value,
  });
  factoryStatus.value = "LLM 配置已保存";
}

async function runFactory() {
  if (!requirement.value.trim()) {
    return;
  }
  factoryRunning.value = true;
  factoryLogs.value = [];
  factoryStatus.value = "流水线启动中…";

  try {
    const started = await startFactoryRun(requirement.value, true);
    if (!("run_id" in started)) {
      factoryStatus.value = "同步模式完成";
      await refreshSchemaFromServer();
      return;
    }

    const runId = started.run_id;
    factoryStatus.value = `运行中 · ${runId}`;

    const finalRun = await pollRunUntilDone(runId, (run) => {
      factoryStatus.value = `阶段: ${run.status}`;
      const last = run.logs?.[run.logs.length - 1];
      if (last) {
        factoryLogs.value = [
          ...factoryLogs.value.slice(-8),
          `[${last.phase}] ${last.message}`,
        ];
      }
    });

    if (finalRun.status === "completed") {
      factoryStatus.value = `完成 · 模块 ${finalRun.module_id} · schema v${finalRun.schema_version ?? "?"}`;
      await refreshSchemaFromServer();
    } else {
      factoryStatus.value = `失败: ${finalRun.last_error ?? "未知错误"}`;
    }
  } catch (e) {
    factoryStatus.value = e instanceof Error ? e.message : String(e);
  } finally {
    factoryRunning.value = false;
  }
}

function closeDrawer() {
  drawerOpen.value = false;
}

function onGlobalKeydown(e: KeyboardEvent) {
  if (e.key === "Escape" && drawerOpen.value) {
    closeDrawer();
  }
}

onMounted(async () => {
  window.addEventListener("keydown", onGlobalKeydown);
  await loadConfig();
  await loadShellStatus();
  schemaVersion.value = await getSchemaVersion();
  versionPollTimer = setInterval(async () => {
    if (!factoryRunning.value) {
      await refreshSchemaFromServer();
      await loadShellStatus();
    }
  }, 5000);
});

onUnmounted(() => {
  window.removeEventListener("keydown", onGlobalKeydown);
  if (versionPollTimer) {
    clearInterval(versionPollTimer);
  }
});
</script>

<template>
  <div
    class="min-h-screen bg-genesis-950 bg-[radial-gradient(ellipse_at_top,_rgba(34,211,238,0.06)_0%,_transparent_55%)] text-slate-100 font-sans"
  >
    <div class="fixed top-3 right-3 z-[70] flex items-center gap-2 pointer-events-none">
      <span
        class="pointer-events-auto rounded-full border border-cyan-500/30 bg-slate-900/80 px-3 py-1 text-[10px] font-mono uppercase tracking-wider text-cyan-300/90"
      >
        {{ shellMode === "ide" ? "IDE 工作台" : "进化产物" }} · v{{ schemaVersion }}
      </span>
      <button
        type="button"
        class="pointer-events-auto rounded-lg border border-slate-600 bg-slate-900/90 px-3 py-1.5 text-xs hover:border-cyan-500/50 transition-colors"
        @click="drawerOpen ? closeDrawer() : (drawerOpen = true)"
      >
        {{ drawerOpen ? "关闭" : "引擎设置" }}
      </button>
    </div>

    <button
      v-if="drawerOpen"
      type="button"
      class="fixed inset-0 z-[55] bg-black/50 backdrop-blur-[2px] cursor-default"
      aria-label="关闭设置"
      @click="closeDrawer"
    />

    <aside
      v-if="drawerOpen"
      class="fixed top-0 right-0 z-[60] h-full w-full max-w-md border-l border-cyan-500/20 bg-slate-900/95 backdrop-blur-xl shadow-2xl overflow-y-auto p-5"
      role="dialog"
      aria-modal="true"
      aria-labelledby="engine-settings-title"
    >
      <div class="flex items-start justify-between gap-3 mb-4">
        <div>
          <p class="text-[10px] uppercase tracking-[0.35em] text-cyan-400/90 mb-2">
            Engine Settings · Agent Factory
          </p>
          <h2 id="engine-settings-title" class="text-base font-semibold">
            LLM 与备用流水线
          </h2>
        </div>
        <button
          type="button"
          class="shrink-0 rounded-lg border border-slate-600 px-3 py-1.5 text-xs text-slate-300 hover:border-cyan-500/50 hover:text-cyan-200 transition-colors"
          aria-label="关闭"
          @click="closeDrawer"
        >
          ✕
        </button>
      </div>
      <p class="text-xs text-genesis-muted mb-4">
        主进化入口在 IDE 右侧「自进化指令台」。此处用于配置密钥，或在不打开 IDE 时手动跑一轮工厂。点击遮罩、按 Esc 或点 ✕ 可关闭。
      </p>

      <div class="grid gap-4 mb-4">
        <label class="text-xs text-genesis-muted">
          LLM 提供商
          <select
            v-model="provider"
            class="mt-1 w-full rounded-lg bg-genesis-950 border border-slate-700 px-3 py-2 text-sm"
          >
            <option value="mock">MOCK（离线演示）</option>
            <option value="openai">OpenAI</option>
            <option value="deepseek">DeepSeek</option>
          </select>
        </label>
        <label class="text-xs text-genesis-muted">
          API Key
          <input
            v-model="apiKey"
            type="password"
            placeholder="sk-..."
            class="mt-1 w-full rounded-lg bg-genesis-950 border border-slate-700 px-3 py-2 text-sm font-mono"
          />
        </label>
        <input
          v-model="model"
          placeholder="模型（可选）"
          class="w-full rounded-lg bg-genesis-950 border border-slate-700 px-3 py-2 text-sm"
        />
        <button
          type="button"
          class="rounded-lg border border-slate-600 px-4 py-2 text-sm hover:border-cyan-500/50"
          @click="saveConfig"
        >
          保存密钥
        </button>
      </div>

      <textarea
        v-model="requirement"
        rows="3"
        class="w-full rounded-xl bg-genesis-950 border border-slate-700 px-4 py-3 text-sm mb-3"
      />
      <button
        type="button"
        :disabled="factoryRunning"
        class="w-full rounded-xl px-5 py-2.5 text-sm font-medium bg-gradient-to-r from-cyan-500 to-indigo-500 text-slate-950 disabled:opacity-50"
        @click="runFactory"
      >
        {{ factoryRunning ? "运行中…" : "备用：启动流水线" }}
      </button>
      <p class="mt-2 text-xs text-genesis-muted font-mono">{{ factoryStatus }}</p>
      <ul
        v-if="factoryLogs.length"
        class="mt-2 text-[11px] font-mono text-slate-400 space-y-1"
      >
        <li v-for="(line, i) in factoryLogs" :key="i">{{ line }}</li>
      </ul>
    </aside>

    <main class="min-h-screen w-full px-2 py-2 md:px-4">
      <SchemaRenderer ref="rendererRef" :auto-fetch="true" />
    </main>
  </div>
</template>
