<script setup lang="ts">
import { computed, inject } from "vue";
import type { FileTreeNode } from "../../api/ide";
import { readSandboxFile } from "../../api/ide";
import { SCHEMA_CONTEXT_KEY } from "../../schema/context";

const props = withDefaults(
  defineProps<{
    nodeId: string;
    title?: string;
    modelKey?: string;
    activeFileKey?: string;
    editorContentKey?: string;
  }>(),
  {
    title: "app_sandbox",
    modelKey: "ide_file_tree",
    activeFileKey: "ide_active_file",
    editorContentKey: "ide_editor_content",
  },
);

const schemaContext = inject(SCHEMA_CONTEXT_KEY);
if (!schemaContext) {
  throw new Error("FileTree must be used inside SchemaRenderer");
}
const ctx = schemaContext;

const tree = computed(() => {
  const raw = ctx.getModel<FileTreeNode[]>(props.modelKey, []);
  return Array.isArray(raw) ? raw : [];
});

const activePath = computed(
  () => ctx.getModel<string>(props.activeFileKey, "") || "",
);

interface FlatRow {
  node: FileTreeNode;
  depth: number;
}

function flatten(nodes: FileTreeNode[], depth = 0): FlatRow[] {
  const rows: FlatRow[] = [];
  for (const node of nodes) {
    rows.push({ node, depth });
    if (node.children?.length) {
      rows.push(...flatten(node.children, depth + 1));
    }
  }
  return rows;
}

const flatRows = computed(() => flatten(tree.value));

function languageForPath(path: string): string {
  if (path.endsWith(".py")) return "python";
  if (path.endsWith(".json")) return "json";
  if (path.endsWith(".md")) return "markdown";
  if (path.endsWith(".ts") || path.endsWith(".tsx")) return "typescript";
  if (path.endsWith(".vue")) return "html";
  if (path.endsWith(".css")) return "css";
  return "plaintext";
}

async function selectFile(node: FileTreeNode) {
  if (node.type !== "file") return;
  ctx.setModel(props.activeFileKey, node.path);
  try {
    const file = await readSandboxFile(node.path);
    ctx.setModel(props.editorContentKey, file.content);
    ctx.setModel("ide_monaco_language", languageForPath(node.path));
  } catch (e) {
    ctx.setModel(
      props.editorContentKey,
      `# 无法读取 ${node.path}\n# ${e instanceof Error ? e.message : String(e)}`,
    );
  }
}
</script>

<template>
  <div
    :data-node-id="nodeId"
    class="flex h-[72vh] flex-col rounded-xl border border-cyan-500/20 bg-slate-950/50 overflow-hidden"
  >
    <div
      class="border-b border-slate-800/80 px-3 py-2 text-xs uppercase tracking-[0.2em] text-cyan-300/90"
    >
      {{ title }}
    </div>
    <div class="flex-1 overflow-y-auto p-2 text-sm font-mono">
      <button
        v-for="{ node, depth } in flatRows"
        :key="node.id"
        type="button"
        :style="{ paddingLeft: `${depth * 12 + 8}px` }"
        :class="[
          'w-full text-left rounded px-2 py-1 text-xs transition-colors',
          node.type === 'file'
            ? 'hover:bg-cyan-500/10 hover:text-cyan-200 text-slate-400'
            : 'text-slate-600 cursor-default',
          node.type === 'file' && node.path === activePath
            ? 'bg-cyan-500/15 text-cyan-200'
            : '',
        ]"
        @click="node.type === 'file' && selectFile(node)"
      >
        <span class="mr-1">{{ node.type === "directory" ? "▸" : "·" }}</span
        >{{ node.name }}
      </button>
      <p v-if="!flatRows.length" class="px-2 py-4 text-xs text-slate-500">
        空目录，点「刷新文件树」
      </p>
    </div>
  </div>
</template>
