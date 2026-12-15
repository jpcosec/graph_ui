// Pantalla Drawer: trabajo diferido de GET /api/view/drawer (solo lectura; la
// promoción a tarea es `deskops add task --from-drawer`, se muestra su comando).
import {useState} from 'react';
import {Card} from '@astryxdesign/core/Card';
import {HStack, VStack} from '@astryxdesign/core/Stack';
import {Text} from '@astryxdesign/core/Text';
import {Badge} from '@astryxdesign/core/Badge';
import {Button} from '@astryxdesign/core/Button';
import {useView, type DrawerItem} from '../api';
import {drawerTitle, viewSuffix} from '../actions';
import type {ScreenProps} from './Board';
import {Loading, Page, Prose} from './shared';

export function DrawerView({desk, refreshKey}: ScreenProps) {
  const state = useView<{tasks: DrawerItem[]; count: number}>(viewSuffix('drawer', {desk, refresh: refreshKey}));
  const [selected, setSelected] = useState<string | null>(null);
  const [copyStatus, setCopyStatus] = useState<string | null>(null);

  const copyCommand = async (command: string) => {
    try {
      await navigator.clipboard.writeText(command);
      setCopyStatus('Copiado.');
    } catch (e) {
      setCopyStatus(`No se pudo copiar (${String(e)}); selecciona el texto y cópialo a mano.`);
    }
  };
  return (
    <Page title="Drawer" hint="Tree Table · trabajo diferido; una tarea se escribe con deskops add task --from-drawer">
      <Loading state={state}>
        {drawer => {
          const item = drawer.tasks.find(t => t.id === selected);
          return (
            <HStack gap={5} vAlign="start">
              <VStack gap={1} width="50%">
                <Badge label={`${drawer.count} elementos`} variant="neutral" />
                {drawer.tasks.map(t => (
                  <Button key={t.id} label={drawerTitle(t)} variant={t.id === selected ? 'primary' : 'secondary'} onClick={() => setSelected(t.id)} />
                ))}
              </VStack>
              <Card padding={4} width="50%">
                {item ? (
                  <VStack gap={3}>
                    <Text weight="semibold">{drawerTitle(item)}</Text>
                    {item.path && <Text size="sm" color="secondary" style={{fontFamily: 'monospace'}}>{item.path}</Text>}
                    {item.command && (
                      <VStack gap={1}>
                        <Text size="sm" color="secondary">Pasar al desk: autorar la tarea con este comando (no hay botón que escriba).</Text>
                        <Text size="sm" style={{fontFamily: 'monospace', whiteSpace: 'pre-wrap', wordBreak: 'break-all'}}>{item.command}</Text>
                        <HStack gap={2} vAlign="center">
                          <Button size="sm" label="Copiar comando" variant="secondary" onClick={() => void copyCommand(item.command ?? '')} />
                          {copyStatus && <Text size="sm" color="secondary">{copyStatus}</Text>}
                        </HStack>
                      </VStack>
                    )}
                    <Prose text={item.markdown.replace(/^---[\s\S]*?---\n/, '')} />
                  </VStack>
                ) : (
                  <Text color="secondary">Elige un elemento.</Text>
                )}
              </Card>
            </HStack>
          );
        }}
      </Loading>
    </Page>
  );
}
