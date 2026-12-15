import {useEffect, useState} from 'react';
import ELK from 'elkjs/lib/elk-api.js';
import {Theme} from '@astryxdesign/core/theme';
import {Button} from '@astryxdesign/core/Button';
import {Text, Heading} from '@astryxdesign/core/Text';
import {Layout} from '@astryxdesign/core/Layout';
import {Stack} from '@astryxdesign/core/Stack';
import {SegmentedControl, SegmentedControlItem} from '@astryxdesign/core/SegmentedControl';
import {GraphEditor, type GraphEditorClient, type GraphSelection} from '../components/GraphEditor';
import {themes, defaultThemeSlug} from './astryx-themes';
import {elkWorkerUrl} from '../lib/elk';
// @ts-ignore -- módulos puros .mjs de lib/notation, sin tipos
import {exportSvg} from '../lib/notation/notation-svg.mjs';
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
  const [fixtureSvg, setFixtureSvg] = useState<string | null>(null);

  // La demo dibuja un spec de fixture con los módulos puros del paquete
  // (lib/notation) y ELK en su worker vía Vite (lib/elk): el modo lector
  // estático, sin cliente ni servidor.
  useEffect(() => {
    let live = true;
    const elk = new ELK({
      workerFactory: () => new Worker(elkWorkerUrl),
    });
    (exportSvg as (view: unknown, opts: {elk: unknown}) => Promise<string>)(fixture, {elk})
      .then((svg: string) => {
        if (live) setFixtureSvg(svg);
      })
      .catch(() => {
        if (live) setFixtureSvg(null);
      })
      .finally(() => elk.terminateWorker?.());
    return () => {
      live = false;
    };
  }, []);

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
                setFocusRequest((prev) => ({nodeId: 'demo', nonce: (prev?.nonce ?? 0) + 1}))
              }
            />
          </Stack>
        }
        content={
          <div style={{height: '100%', padding: 8}}>
            <GraphEditor
              client={demoClient}
              theme={mode}
              onSelectionChange={setSelection}
              focusRequest={focusRequest}
            />
            {fixtureSvg ? (
              <div
                data-testid="demo-notation-fixture"
                style={{overflow: 'auto', maxHeight: '60vh'}}
                dangerouslySetInnerHTML={{__html: fixtureSvg}}
              />
            ) : (
              <Text data-testid="demo-notation-fixture">Dibujando el spec fixture…</Text>
            )}
          </div>
        }
      />
    </Theme>
  );
}
