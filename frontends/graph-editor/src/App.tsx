import {useState} from 'react';
import {Theme} from '@astryxdesign/core/theme';
import {Button} from '@astryxdesign/core/Button';
import {Text, Heading} from '@astryxdesign/core/Text';
import {Layout} from '@astryxdesign/core/Layout';
import {Stack} from '@astryxdesign/core/Stack';
import {SegmentedControl, SegmentedControlItem} from '@astryxdesign/core/SegmentedControl';
import {GraphEditor, type GraphEditorClient, type GraphSelection} from '../components/GraphEditor';
import {themes, defaultThemeSlug} from './astryx-themes';
import fixture from '../../../tests/fixtures/notation-view-class.json';

const demoClient: GraphEditorClient = {
  documents: async () => [],
  notationView: async () => null,
  evaluateView: async () => null,
};

export function App() {
  const [mode, setMode] = useState<'light' | 'dark'>('light');
  const [selection, setSelection] = useState<GraphSelection | null>(null);
  const [focusRequest, setFocusRequest] = useState<{nodeId: string; nonce: number} | null>(null);

  return (
    <Theme theme={themes[defaultThemeSlug]} mode={mode}>
      <Layout
        start={
          <Stack gap={3} padding={4}>
            <Heading level={2}>graph-editor</Heading>
            <SegmentedControl
              value={mode}
              onChange={(v: string) => setMode(v as 'light' | 'dark')}
              label="Tema"
            >
              <SegmentedControlItem value="light" label="Claro" />
              <SegmentedControlItem value="dark" label="Oscuro" />
            </SegmentedControl>
            <Text data-testid="demo-selection">
              {selection ? selection.nodeId : 'sin selección'}
            </Text>
            <Button
              label="Enfocar nodo demo"
              variant="secondary"
              onClick={() =>
                setFocusRequest((prev) => ({nodeId: fixture.nodes[0].doc, nonce: (prev?.nonce ?? 0) + 1}))
              }
            />
          </Stack>
        }
        content={
          <div style={{height: '100%', padding: 8}}>
            <GraphEditor
              client={demoClient}
              view={fixture}
              onSelectionChange={setSelection}
              focusRequest={focusRequest}
              anchors={[
                {ref: `#node/${fixture.nodes[0].doc}`},
                {ref: `#node/${fixture.nodes[1].doc}`, status: 'lost'},
                {ref: `#edge/${fixture.links[0].doc}`, status: 'changed'},
              ]}
            />
          </div>
        }
      />
    </Theme>
  );
}
