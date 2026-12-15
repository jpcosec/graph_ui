// Pantalla Drawer: trabajo diferido de GET /api/view/drawer (solo lectura; la
// promoción a tarea es `deskops add task --from-drawer`, se muestra su comando).
import {useState} from 'react';
import {Card} from '@astryxdesign/core/Card';
import {HStack, VStack} from '@astryxdesign/core/Stack';
import {Text} from '@astryxdesign/core/Text';
import {Badge} from '@astryxdesign/core/Badge';
import {Button} from '@astryxdesign/core/Button';
import {useView, type DrawerItem} from '../api';
import {drawerTitle} from '../actions';
import {Loading, Page, Prose} from './shared';

export function DrawerView() {
  const state = useView<{tasks: DrawerItem[]; count: number}>('drawer');
  const [selected, setSelected] = useState<string | null>(null);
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
