// Test double for @forge/react: every UI Kit component becomes a host element with its own name, so a rendered
// panel can be inspected with react-test-renderer (type, props, text) without the Forge runtime.
import React from 'react';

const host = (name) => {
  const Component = (props) => React.createElement(name, props, props.children);
  Component.displayName = name;
  return Component;
};

export const Box = host('Box');
export const Button = host('Button');
export const Em = host('Em');
export const EmptyState = (props) => React.createElement('EmptyState', props, props.header, props.description, props.primaryAction);
export const Heading = host('Heading');
export const Inline = host('Inline');
export const Link = host('Link');
export const List = host('List');
export const ListItem = host('ListItem');
export const Lozenge = host('Lozenge');
export const SectionMessage = (props) => React.createElement('SectionMessage', props, props.title, props.children, props.actions);
export const SectionMessageAction = host('SectionMessageAction');
export const Skeleton = host('Skeleton');
export const Spinner = host('Spinner');
export const Stack = host('Stack');
export const Strong = host('Strong');
export const Tag = (props) => React.createElement('Tag', props, props.text);
export const TagGroup = host('TagGroup');
export const Text = host('Text');
export const Code = host('Code');
export const DynamicTable = (props) => React.createElement('DynamicTable', props, ...(props.rows ?? []).flatMap((r) => r.cells.map((c) => React.createElement('Cell', { key: r.key + c.key }, c.content))));
export const xcss = (style) => style;

export const rendered = [];
const ForgeReconciler = { render: (element) => { rendered.push(element); } };
export default ForgeReconciler;
export const Label = host('Label');
export const Textfield = host('Textfield');
