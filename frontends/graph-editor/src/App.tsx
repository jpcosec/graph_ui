import {useState} from 'react';
import {Theme} from '@astryxdesign/core/theme';
import {Button} from '@astryxdesign/core/Button';
import {Text, Heading} from '@astryxdesign/core/Text';
import {Layout} from '@astryxdesign/core/Layout';
import {Stack} from '@astryxdesign/core/Stack';
import {SegmentedControl, SegmentedControlItem} from '@astryxdesign/core/SegmentedControl';
import {GraphEditor, type GraphSelection} from '../components/GraphEditor';
import {createSldbGraphClient} from '../lib/sldb-client';
import {themes, defaultThemeSlug} from './astryx-themes';
import fixture from '../../../tests/fixtures/notation-view-class.json';

// La demo dibuja con el cliente de @sldb/surface-core: con VITE_SLDB_URL
// apunta a un `sldb serve` real; sin ella, el mismo cliente HTTP habla con
// un fetch que sirve el fixture en las rutas de surface-core (/graph,
// /notations/view, /views/projection/evaluate), sin servidor.
const sldbUrl = import.meta.env.VITE_SLDB_URL as string | undefined;
const fixtureFetch = async (input: string, init?: RequestInit) => {
  const url = String(input);
  const json = (body: unknown) => new Response(JSON.stringify(body), {status: 200, headers: {'Content-Type': 'application/json'}});
  if (url.startsWith('/graph'))
    return json({documents: [{id: fixture.spec, model_name: 'SpecDoc', path: '', payload: {title: fixture.title}}]});
  if (url.startsWith('/notations/view')) return json(fixture);
  if (url.startsWith('/views/projection/evaluate')) return json({view: {}, nodes: [], edges: [], layout: {}, spec: {}, gaps: []});
  return fetch(input, init);
};
const demoClient = sldbUrl ? createSldbGraphClient(sldbUrl) : createSldbGraphClient('', fixtureFetch);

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
              view={sldbUrl ? undefined : fixture}
              spec={sldbUrl ? fixture.spec : undefined}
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
