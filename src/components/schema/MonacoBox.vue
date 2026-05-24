<script setup lang="ts">
import {
  computed,
  inject,
  onBeforeUnmount,
  onMounted,
  ref,
  shallowRef,
  watch,
} from "vue";
import * as monaco from "monaco-editor";
import type { EventBinding, SchemaEventName } from "../../schema/types";
import { SCHEMA_CONTEXT_KEY } from "../../schema/context";

const props = withDefaults(
  defineProps<{
    nodeId: string;
    modelKey: string;
    language?: string;
    height?: string;
    readOnly?: boolean;
    title?: string;
    titleModelKey?: string;
    minimap?: boolean;
    wordWrap?: boolean;
    changeEventBinding?: EventBinding;
    changeDebounceMs?: number;
  }>(),
  {
    language: "python",
    height: "280px",
    readOnly: false,
    minimap: false,
    wordWrap: true,
    changeDebounceMs: 400,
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

const schemaContext = inject(SCHEMA_CONTEXT_KEY);
if (!schemaContext) {
  throw new Error("MonacoBox must be used inside SchemaRenderer");
}
const ctx = schemaContext;

const containerRef = ref<HTMLDivElement | null>(null);
const editorRef = shallowRef<monaco.editor.IStandaloneCodeEditor | null>(null);
let debounceTimer: ReturnType<typeof setTimeout> | null = null;

const initialValue = computed(() => {
  const value = ctx.getModel<string>(props.modelKey, "");
  return typeof value === "string" ? value : JSON.stringify(value, null, 2);
});

const displayTitle = computed(() => {
  if (props.titleModelKey) {
    const v = ctx.getModel<string>(props.titleModelKey, "");
    if (v) return v;
  }
  return props.title ?? "";
});

const editorLanguage = computed(() => {
  const fromModel = ctx.getModel<string>("ide_monaco_language", "");
  if (fromModel) return fromModel;
  return props.language;
});

function defineGenesisTheme() {
  monaco.editor.defineTheme("genesis-dark", {
    base: "vs-dark",
    inherit: true,
    rules: [
      { token: "comment", foreground: "64748b", fontStyle: "italic" },
      { token: "keyword", foreground: "22d3ee", fontStyle: "bold" },
      { token: "string", foreground: "a5b4fc" },
      { token: "number", foreground: "fbbf24" },
    ],
    colors: {
      "editor.background": "#0a0e1700",
      "editor.foreground": "#e2e8f0",
      "editor.lineHighlightBackground": "#1e293b55",
      "editor.selectionBackground": "#22d3ee33",
      "editorCursor.foreground": "#22d3ee",
      "editorLineNumber.foreground": "#475569",
      "editorLineNumber.activeForeground": "#22d3ee",
      "editorWidget.background": "#111827",
      "editorSuggestWidget.background": "#111827",
    },
  });
}

function flushChange() {
  const editor = editorRef.value;
  if (!editor || !props.changeEventBinding) {
    return;
  }
  const value = editor.getValue();
  ctx.setModel(props.modelKey, value);
  emit("schemaEvent", {
    event: "change",
    binding: props.changeEventBinding,
    extra: {
      length: value.length,
      language: props.language,
    },
  });
}

function scheduleChange() {
  if (debounceTimer) {
    clearTimeout(debounceTimer);
  }
  debounceTimer = setTimeout(() => {
    flushChange();
    debounceTimer = null;
  }, props.changeDebounceMs);
}

onMounted(() => {
  if (!containerRef.value) {
    return;
  }

  defineGenesisTheme();

  const editor = monaco.editor.create(containerRef.value, {
    value: initialValue.value,
    language: editorLanguage.value,
    theme: "genesis-dark",
    readOnly: props.readOnly,
    automaticLayout: true,
    minimap: { enabled: props.minimap },
    wordWrap: props.wordWrap ? "on" : "off",
    fontFamily: "Consolas, 'Cascadia Code', 'Fira Code', monospace",
    fontSize: 13,
    lineHeight: 20,
    padding: { top: 12, bottom: 12 },
    scrollBeyondLastLine: false,
    renderLineHighlight: "all",
    smoothScrolling: true,
    cursorBlinking: "smooth",
    bracketPairColorization: { enabled: true },
  });

  editor.onDidChangeModelContent(() => {
    const value = editor.getValue();
    ctx.setModel(props.modelKey, value);
    scheduleChange();
  });

  editorRef.value = editor;
});

watch(editorLanguage, (lang) => {
  const editor = editorRef.value;
  if (!editor) return;
  const model = editor.getModel();
  if (model) {
    monaco.editor.setModelLanguage(model, lang);
  }
});

watch(
  () => ctx.models[props.modelKey],
  (external) => {
    const editor = editorRef.value;
    if (!editor || external === undefined) {
      return;
    }
    const next =
      typeof external === "string" ? external : JSON.stringify(external, null, 2);
    if (editor.getValue() !== next) {
      editor.setValue(next);
    }
  },
);

onBeforeUnmount(() => {
  if (debounceTimer) {
    clearTimeout(debounceTimer);
  }
  editorRef.value?.dispose();
  editorRef.value = null;
});
</script>

<template>
  <div
    :data-node-id="nodeId"
    class="rounded-xl border border-cyan-500/20 bg-slate-950/60 backdrop-blur-md overflow-hidden shadow-[inset_0_0_30px_rgba(34,211,238,0.06)]"
  >
    <div
      v-if="displayTitle"
      class="flex items-center justify-between border-b border-slate-800/80 px-4 py-2"
    >
      <span class="text-xs uppercase tracking-[0.25em] text-cyan-300/90 truncate">
        {{ displayTitle }}
      </span>
      <span class="font-mono text-[10px] text-slate-500">{{ editorLanguage }}</span>
    </div>
    <div
      ref="containerRef"
      class="w-full"
      :style="{ height }"
    />
  </div>
</template>
