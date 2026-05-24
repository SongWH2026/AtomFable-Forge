<script setup lang="ts">
import { computed } from "vue";
import type {
  EventBinding,
  SchemaEventName,
  UISchemaNode,
} from "../../schema/types";
import { resolveSemanticComponent } from "./registry";
import SchemaNode from "./SchemaNode.vue";

const props = defineProps<{
  node: UISchemaNode;
}>();

const emit = defineEmits<{
  schemaEvent: [
    payload: {
      node: UISchemaNode;
      event: SchemaEventName;
      binding: EventBinding;
      extra?: Record<string, unknown>;
      modelValue?: unknown;
    },
  ];
}>();

const resolved = computed(() => resolveSemanticComponent(props.node.type));

const bindProps = computed(() => {
  const base: Record<string, unknown> = {
    ...(props.node.props ?? {}),
    nodeId: props.node.id,
  };

  if (props.node.type === "ActionButton") {
    const binding = props.node.events?.click ?? props.node.events?.submit;
    if (binding) {
      base.eventBinding = binding;
      base.eventName = props.node.events?.submit ? "submit" : "click";
    }
  }

  if (props.node.type === "DataList") {
    const binding =
      props.node.events?.select ??
      props.node.events?.click ??
      props.node.events?.change;
    if (binding) {
      base.eventBinding = binding;
      base.eventName = props.node.events?.select
        ? "select"
        : props.node.events?.click
          ? "click"
          : "change";
    }
    if (!Array.isArray(base.items)) {
      base.items = [];
    }
  }

  if (props.node.type === "MonacoBox") {
    if (props.node.modelKey) {
      base.modelKey = props.node.modelKey;
    }
    const titleProp = props.node.props?.title;
    if (typeof titleProp === "string" && titleProp.includes("_")) {
      base.titleModelKey = titleProp;
    }
    if (props.node.events?.change) {
      base.changeEventBinding = props.node.events.change;
    }
    if (props.node.events?.input) {
      base.changeEventBinding = props.node.events.input;
    }
  }

  if (props.node.type === "FileTree") {
    const p = props.node.props ?? {};
    if (p.modelKey) base.modelKey = p.modelKey;
    if (p.activeFileKey) base.activeFileKey = p.activeFileKey;
    if (p.editorContentKey) base.editorContentKey = p.editorContentKey;
    if (p.title) base.title = p.title;
  }

  if (props.node.type === "EvolutionConsole") {
    const p = props.node.props ?? {};
    if (p.title) base.title = p.title;
    if (p.requirementKey) base.requirementKey = p.requirementKey;
    if (p.logKey) base.logKey = p.logKey;
    const binding = props.node.events?.submit;
    if (binding) {
      base.submitEventBinding = binding;
      base.submitEventName = "submit";
    }
  }

  if (props.node.type === "LogStream") {
    const p = props.node.props ?? {};
    Object.assign(base, p);
  }

  if (props.node.type === "DiffView") {
    const p = props.node.props ?? {};
    Object.assign(base, p);
  }

  return base;
});

const hasChildren = computed(
  () =>
    props.node.type === "SystemContainer" &&
    Array.isArray(props.node.children) &&
    props.node.children.length > 0,
);

function onSchemaEvent(detail: {
  event: SchemaEventName;
  binding: EventBinding;
  extra?: Record<string, unknown>;
  modelValue?: unknown;
}) {
  emit("schemaEvent", {
    node: props.node,
    event: detail.event,
    binding: detail.binding,
    extra: detail.extra,
    modelValue: detail.modelValue,
  });
}
</script>

<template>
  <component
    :is="resolved"
    v-if="resolved"
    v-bind="bindProps"
    @schema-event="onSchemaEvent"
  >
    <template v-if="hasChildren">
      <SchemaNode
        v-for="child in node.children"
        :key="child.id"
        :node="child"
        @schema-event="
          (payload) =>
            $emit('schemaEvent', payload)
        "
      />
    </template>
  </component>
  <div
    v-else
    class="rounded-lg border border-rose-500/40 bg-rose-950/30 px-4 py-3 text-sm text-rose-300"
  >
    未知组件类型: {{ node.type }} (id={{ node.id }})
  </div>
</template>
