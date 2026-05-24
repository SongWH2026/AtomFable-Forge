<script setup lang="ts">
import { onMounted, provide, reactive, ref, watch } from "vue";
import { apiClient } from "../api/client";
import { switchEngineShell } from "../api/ide";
import { dispatchUIEvent, fetchUISchema } from "../api/ui";
import { createSchemaContext, SCHEMA_CONTEXT_KEY } from "../schema/context";
import type {
  EventBinding,
  SchemaEventName,
  SchemaEventPayload,
  UISchemaDocument,
  UISchemaNode,
} from "../schema/types";
import SchemaNode from "./schema/SchemaNode.vue";

const props = withDefaults(
  defineProps<{
    schema?: UISchemaDocument;
    autoFetch?: boolean;
  }>(),
  {
    autoFetch: true,
  },
);

const document = ref<UISchemaDocument | null>(null);
const loading = ref(true);
const error = ref<string | null>(null);
const lastEventLog = ref<string | null>(null);
const models = reactive<Record<string, unknown>>({});

const schemaContext = createSchemaContext(models, async (event) => {
  return dispatchUIEvent(event);
});

provide(SCHEMA_CONTEXT_KEY, schemaContext);

function hydrateModels(initial?: Record<string, unknown>) {
  if (!initial) {
    return;
  }
  for (const [key, value] of Object.entries(initial)) {
    models[key] = value;
  }
}

function applyDocument(doc: UISchemaDocument) {
  document.value = doc;
  Object.keys(models).forEach((key) => {
    delete models[key];
  });
  hydrateModels(doc.models);
}

async function loadFromApi() {
  loading.value = true;
  error.value = null;
  try {
    const doc = await fetchUISchema();
    applyDocument(doc);
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
    document.value = null;
  } finally {
    loading.value = false;
  }
}

async function handleSchemaEvent(detail: {
  node: UISchemaNode;
  event: SchemaEventName;
  binding: EventBinding;
  extra?: Record<string, unknown>;
  modelValue?: unknown;
}) {
  const { node, event, binding, extra, modelValue } = detail;

  let resolvedModelValue = modelValue;
  if (resolvedModelValue === undefined && node.modelKey) {
    resolvedModelValue = models[node.modelKey];
  }

  const payload: SchemaEventPayload = {
    nodeId: node.id,
    type: node.type,
    event,
    action: binding.action,
    endpoint: binding.endpoint,
    method: binding.method,
    timestamp: new Date().toISOString(),
    payload: {
      ...(binding.payload ?? {}),
      ...(extra ?? {}),
    },
    modelKey: node.modelKey,
    modelValue: resolvedModelValue,
  };

  try {
    const response = await schemaContext.emit(payload);

    if (binding.endpoint) {
      const method = (binding.method ?? "POST").toUpperCase();

      if (binding.action === "ide_refresh_tree" && method === "GET") {
        const { data } = await apiClient.get<{ tree?: unknown[] }>(
          binding.endpoint,
        );
        if (Array.isArray(data.tree)) {
          models.ide_file_tree = data.tree;
        }
        lastEventLog.value = `${payload.action} → ${response.message ?? "ok"}`;
        return;
      }

      if (
        binding.action.startsWith("engine_shell_") &&
        binding.endpoint === "/genesis/engine/shell"
      ) {
        const mode =
          binding.payload?.mode === "product" ? "product" : "ide";
        const switched = await switchEngineShell(mode);
        await loadFromApi();
        lastEventLog.value = switched.message ?? `已切换至 ${mode}`;
        return;
      }

      if (binding.action === "trigger_inner_evolution") {
        lastEventLog.value =
          response.message ?? "进化请求已由指令台处理";
        return;
      }

      if (method === "GET") {
        const { data } = await apiClient.get(binding.endpoint);
        lastEventLog.value = `${payload.action} → ${response.message ?? "ok"} | GET ${binding.endpoint}`;
        void data;
      } else if (method === "POST") {
        const body =
          binding.endpoint === "/genesis/engine/shell"
            ? (binding.payload ?? { mode: "ide" })
            : payload;
        await apiClient.post(binding.endpoint, body);
        if (binding.endpoint === "/genesis/engine/shell") {
          await loadFromApi();
        }
        lastEventLog.value = `${payload.action} → ${response.message ?? "ok"} | POST ${binding.endpoint}`;
      } else {
        lastEventLog.value = `${payload.action} → ${response.message ?? "ok"}`;
      }
    } else {
      lastEventLog.value = `${payload.action} → ${response.message ?? "ok"}`;
      if (binding.action === "ide_refresh_tree") {
        await loadFromApi();
      }
    }
  } catch (e) {
    lastEventLog.value = `${payload.action} → 失败: ${
      e instanceof Error ? e.message : String(e)
    }`;
  }
}

onMounted(async () => {
  if (props.schema) {
    applyDocument(props.schema);
    loading.value = false;
    return;
  }
  if (props.autoFetch) {
    await loadFromApi();
  } else {
    loading.value = false;
  }
});

watch(
  () => props.schema,
  (next) => {
    if (next) {
      applyDocument(next);
      loading.value = false;
      error.value = null;
    }
  },
  { deep: true },
);

function applySchema(doc: UISchemaDocument) {
  applyDocument(doc);
  loading.value = false;
  error.value = null;
}

defineExpose({
  reload: loadFromApi,
  applySchema,
  models,
  document,
});
</script>

<template>
  <div class="min-h-full w-full text-slate-100">
    <div
      v-if="loading"
      class="flex flex-col items-center justify-center gap-4 py-24"
    >
      <div
        class="h-12 w-12 rounded-full border-2 border-cyan-400/30 border-t-cyan-400 animate-spin"
      />
      <p class="text-sm text-genesis-muted tracking-widest uppercase">
        正在加载 UI Schema 协议…
      </p>
    </div>

    <div
      v-else-if="error"
      class="mx-auto max-w-lg rounded-xl border border-rose-500/30 bg-rose-950/20 p-6 text-center"
    >
      <p class="text-rose-300 font-medium">协议加载失败</p>
      <p class="mt-2 text-sm text-rose-200/80">{{ error }}</p>
      <button
        type="button"
        class="mt-4 rounded-lg border border-rose-400/40 px-4 py-2 text-sm text-rose-200 hover:bg-rose-500/10 transition-colors"
        @click="loadFromApi"
      >
        重试
      </button>
    </div>

    <div
      v-else-if="document?.root"
      class="flex flex-col gap-4"
      :class="document.shellMode === 'ide' ? 'min-h-screen' : ''"
    >
      <header
        v-if="document.title && document.shellMode !== 'ide'"
        class="flex items-center justify-between border-b border-slate-800/80 pb-4"
      >
        <div>
          <p class="text-[10px] uppercase tracking-[0.35em] text-cyan-400/80">
            Genesis Protocol UI
          </p>
          <h1 class="mt-1 text-xl font-semibold text-slate-100">
            {{ document.title }}
          </h1>
          <p class="mt-1 text-xs text-genesis-muted font-mono">
            schema v{{ document.version }}
          </p>
        </div>
        <button
          type="button"
          class="rounded-lg border border-slate-700 px-3 py-1.5 text-xs text-slate-300 hover:border-cyan-500/40 hover:text-cyan-200 transition-colors"
          @click="loadFromApi"
        >
          刷新协议
        </button>
      </header>

      <p
        v-if="lastEventLog && document.shellMode !== 'ide'"
        class="text-xs font-mono text-cyan-300/90 bg-cyan-500/5 border border-cyan-500/20 rounded-lg px-3 py-2"
      >
        {{ lastEventLog }}
      </p>

      <SchemaNode :node="document.root" @schema-event="handleSchemaEvent" />
    </div>

    <div
      v-else
      class="rounded-xl border border-dashed border-slate-700 py-16 text-center text-genesis-muted text-sm"
    >
      未收到有效的 UI Schema 根节点
    </div>
  </div>
</template>
