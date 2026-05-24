import type { Component } from "vue";
import type { SemanticComponentType } from "../../schema/types";
import ActionButton from "./ActionButton.vue";
import DataList from "./DataList.vue";
import DiffView from "./DiffView.vue";
import EvolutionConsole from "./EvolutionConsole.vue";
import FileTree from "./FileTree.vue";
import LogStream from "./LogStream.vue";
import MonacoBox from "./MonacoBox.vue";
import SystemContainer from "./SystemContainer.vue";

export const SEMANTIC_COMPONENTS: Record<SemanticComponentType, Component> = {
  SystemContainer,
  ActionButton,
  DataList,
  MonacoBox,
  FileTree,
  EvolutionConsole,
  LogStream,
  DiffView,
};

export function resolveSemanticComponent(
  type: SemanticComponentType,
): Component | null {
  return SEMANTIC_COMPONENTS[type] ?? null;
}
