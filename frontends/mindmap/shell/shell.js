import {useState, useEffect} from 'react';
import {html} from '../shared/html.js';
import {useSource} from '../source/source.js';
import {SKINS, getSkin, setSkin} from './skin.js';
import {useViewContext} from './view-context.js';
import {useBeforeUnload} from './use-before-unload.js';
import {VIEWS} from './registry.js';
import {useRoute, routeFor} from './router.js';
import {useShellDialogs} from './dialogs.js';
import {ConflictDialog} from '../dialogs/conflict-dialog.js';
import {ClassDialog} from '../dialogs/class-dialog.js';
import {CompilerDialog} from '../dialogs/compiler-dialog.js';
import {WorkersPanel} from './workers-panel.js';

// Shell chrome: topbar (brand, view tabs, skin toggle, save state — the last
// two only for the active view's "primary" chrome), the error banner, the
// active view's outlet, and the dialog host (conflicts > shell dialog).
// Everything else (map/schema/brainstorm behaviour) lives in the views
// themselves, registered in ./registry.js. Which view is active is driven by
// the URL, owned by ./router.js: /{facet}/{view.id}.
function ProjectionSelect({kb}) {
  return kb.projections.available.length ? html`<select data-testid="shell-projection-select" className="projection-select" aria-label="Proyección" title="Proyección activa" value=${kb.projections.activeName} onChange=${e=>kb.projections.setActiveName(e.target.value)}><option value="">Todo</option>${kb.projections.available.map(d=>html`<option key=${d.id} value=${d.payload.name}>${d.payload.name}</option>`)}</select>` : '';
}
function SaveControls({primary,saving,dirty,ready,onSave}) {
  return primary ? html`<span className=${'save-state'+(dirty?' unsaved':'')}>${saving?'Guardando…':dirty?'● Cambios sin guardar':'✓ Sin cambios pendientes'}</span><button data-testid="shell-save" className="primary" onClick=${onSave} disabled=${!dirty||saving||!ready}>${saving?'Guardando…':'Guardar en SLDB'}</button>` : '';
}
function ErrorBanner({error,dirty,onReload,onClose}) {
  return error ? html`<div className="error-banner" role="alert"><span>${error}</span><button data-testid="shell-error-reload" onClick=${()=>{if(!dirty||confirm('Descartar los cambios sin guardar y recargar SLDB?'))onReload();}}>Recargar SLDB</button><button data-testid="shell-error-close" aria-label="Cerrar error" onClick=${onClose}>×</button></div>` : '';
}
function ShellDialogs({conflicts,current,documents,models,request,onDialogClose,onReload,onKeep,onResolveReload}) {
  if(conflicts) return html`<${ConflictDialog} conflicts=${conflicts} documents=${documents} onClose=${onKeep} onReload=${onResolveReload}/>`;
  if(current?.kind==='compiler') return html`<${CompilerDialog} request=${request} onClose=${onDialogClose} onRefresh=${onReload}/>`;
  if(current?.kind==='classes') return html`<${ClassDialog} models=${models} request=${request} initialModel=${current.model} onClose=${onDialogClose} onRefresh=${onReload}/>`;
  return '';
}
function ViewTabs({views,viewId,routeFor,navigate}) {
  return views.map(v=>html`<a key=${v.id} data-testid="shell-view-tab" data-view=${v.id} role="tab" href=${routeFor(v)} aria-selected=${viewId===v.id} className=${viewId===v.id?'active':''} onClick=${e=>{e.preventDefault();navigate(v);}}>${v.label}</a>`);
}
export function Shell() {
  const kb=useSource();
  const {request}=useViewContext();
  const documents=kb.documents;
  const dialogs=useShellDialogs();
  const {view:activeView,navigate}=useRoute();
  const viewId=activeView.id;
  const [skin,setSkinState]=useState(()=>getSkin());
  const cycleSkin=()=>setSkinState(setSkin(SKINS[(SKINS.indexOf(skin)+1)%SKINS.length]));
  // A view reports whether one of its own (non-shell) modals is open, so the
  // Ctrl+S handler below can stay off exactly like the old App's did.
  const [viewModalOpen,setViewModalOpen]=useState(false);
  useEffect(()=>{setViewModalOpen(false);},[viewId]);

  const saving=documents.status==='saving',ready=documents.status==='ready'||saving;
  const dialogBlocked=Boolean(dialogs.current||documents.conflicts||viewModalOpen);

  useBeforeUnload(kb.dirtyAny);

  useEffect(()=>{
    if(!activeView.shell.primary||saving||dialogBlocked)return;
    const key=e=>{if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='s'){e.preventDefault();documents.save();}};
    window.addEventListener('keydown',key);
    return ()=>window.removeEventListener('keydown',key);
  },[activeView,saving,dialogBlocked,documents.save]);

  const View=activeView.component;
  return html`<main className="editor" data-saving=${saving} data-view=${viewId}>
    <header className="topbar"><a href="/" data-testid="shell-brand" className="brand"><span>◈</span> KB <strong>Mindmap</strong></a><span className="document-name">Explorar · organizar · editar</span><div className="mode-switch" role="tablist" aria-label="Vistas"><${ViewTabs} views=${VIEWS} viewId=${viewId} routeFor=${routeFor} navigate=${navigate}/></div><${ProjectionSelect} kb=${kb}/><button type="button" data-testid="shell-skin-toggle" className="skin-toggle icon-button" title="Cambiar tema" aria-label="Cambiar tema" onClick=${cycleSkin}>◐</button><${SaveControls} primary=${activeView.shell.primary} saving=${saving} dirty=${documents.dirty} ready=${ready} onSave=${documents.save}/></header>
    <${ErrorBanner} error=${documents.error} dirty=${documents.dirty} onReload=${kb.reload} onClose=${()=>documents.setError('')}/>
    <div className="editor-body"><div className="view-outlet"><${View} key=${viewId} skin=${skin} onModalChange=${setViewModalOpen} navigate=${navigate}/></div><${WorkersPanel} viewId=${viewId} defaultCollapsed=${activeView.shell.workers==='collapsed'}/></div>
    <${ShellDialogs} conflicts=${documents.conflicts} current=${dialogs.current} documents=${documents.working.documents} models=${kb.models.models} request=${request} onDialogClose=${dialogs.close} onReload=${kb.reload} onKeep=${()=>documents.resolveConflicts('keep')} onResolveReload=${()=>documents.resolveConflicts('reload')}/>
  </main>`;
}
