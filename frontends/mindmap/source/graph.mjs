// Document-graph logic: containment/reference metadata declared by the SLDB
// schema (with a legacy per-model fallback), relationships, hierarchy and the
// document mutations that keep the graph consistent (append/remove). Pure,
// DOM-free.

// Legacy fallback for stores whose models do not declare graph metadata yet;
// the primary source is the schema exposed by the adapter.
export const CONTAINMENT = {
  BoardDoc:{tasks:['TaskDoc'],pills:['PillDoc'],rituals:['RitualDoc']},
  TaskDoc:{checklists:['ChecklistDoc'],pills:['PillDoc'],atoms:['AtomDoc']},
  RoutineDoc:{decomposition:['ChecklistDoc','ConditionDoc','OperatorDoc','PrimitiveDoc','StepDoc'],edges:['EdgeDoc']},
  ChecklistDoc:{condition_refs:['ConditionDoc']},
  RitualDoc:{steps:['StepDoc']},
};
export const REFERENCE_FIELDS = new Set(['routine','current_node','entrypoint','source','target','source_id','target_id','condition_ref','condition_refs','allowed_transitions','decomposition','edges','tasks','pills','steps','depends_on','references','conditions','operators','checklists','grounding_atoms','atoms','rituals','terminal_nodes']);
// A document IS an edge, structurally: sldb's RelationDoc convention (and any
// model that follows it) declares string source_id/target_id in its payload.
// Deliberately not keyed by model_name/class — deskops' EdgeDoc uses
// source/target instead and is a node with reference fields, not this.
export function isRelationDocument(doc) {
  return typeof doc?.payload?.source_id==='string' && typeof doc?.payload?.target_id==='string';
}
// sldb's RelationTypeDoc convention, structural like isRelationDocument: a
// document DECLARES a relation type when its payload has a string `name` and
// array `source_types`/`target_types` — regardless of whether every listed
// type is itself a registered class (abstract graph tokens like `sldb_model`
// are filtered by the caller, not here).
export function isRelationTypeDocument(doc) {
  const p=doc?.payload;
  return typeof p?.name==='string' && Array.isArray(p?.source_types) && Array.isArray(p?.target_types);
}
// Export-id alias, sldb/pron convention (see pron's ids.py split_id/join_id):
// 'Model:doc' -> 'doc', 'Store:Model:doc' -> 'doc' (last ':'-segment); a bare
// local id or path passes through unchanged.
export function localIdOf(value) {
  if (typeof value !== 'string') return value;
  const parts = value.split(':');
  return parts.length > 1 ? parts[parts.length - 1] : value;
}
// id/path/basename aliases for every document, so a reference value in any
// of those shapes resolves back to the same document id. Shared by
// `relationships()` here and by the diagram's typed-edge inference
// (relation instances, reference targets) — same resolution rule everywhere.
export function buildAliases(documents) {
  const aliases=new Map();
  documents.forEach(d=>[d.id,d.path,d.payload.id,d.path?.split('/').pop()?.replace(/\.md$/,'')].filter(Boolean).forEach(a=>aliases.set(a,d.id)));
  return aliases;
}
export function resolveAlias(value, aliases) {
  if (typeof value!=='string') return undefined;
  return aliases.get(value)||aliases.get(value.split('/').pop()?.replace(/\.md$/,''))||aliases.get(localIdOf(value));
}
// Grafo declarativo desde el schema SLDB: model -> {field -> [targets]} (contención)
// y model -> Set(fields) (referencias). Es la única fuente cuando el schema
// declara metadatos; si no, se cae al legacy.
export function graphMaps(models) {
  const containment={},references={};
  let declared=false;
  for(const m of models||[]) {
    // Fallback POR MODELO: un modelo que no declara metadatos usa las tablas
    // legacy de su clase; así un store mixto no pierde contención.
    const modelDeclared=(m.containment&&Object.keys(m.containment).length)||(m.references&&m.references.length);
    if(modelDeclared) {
      declared=true;
      containment[m.id]=m.containment||{};
      references[m.id]=new Set(m.references||[]);
    } else {
      containment[m.id]=CONTAINMENT[m.id]||{};
      references[m.id]=null; // null = usar el conjunto legacy global de campos
    }
  }
  if(!declared)return null;
  return {containment,references};
}
export function containmentOf(doc,maps) {
  if(!maps)return CONTAINMENT[doc.model_name];
  return maps.containment[doc.model_name];
}
export function isReferenceField(modelName,field,maps) {
  if(!maps)return REFERENCE_FIELDS.has(field);
  const declared=maps.references[modelName];
  // null: el modelo está en el catálogo pero no declara; undefined: ni siquiera está
  // en el catálogo (p. ej. un documento de un store enlazado cuyo modelo este store no
  // registra). En ambos casos manda el fallback legacy por campo.
  if(declared==null)return REFERENCE_FIELDS.has(field);
  return declared.has(field)||Boolean(maps.containment[modelName]?.[field]);
}
export function relationships(documents,maps) {
  const aliases = buildAliases(documents);
  const result=[];
  documents.forEach(d=>Object.entries(d.payload).forEach(([field,raw])=>{
    if(!isReferenceField(d.model_name,field,maps))return;
    (Array.isArray(raw)?raw:[raw]).forEach(value=>{
      const target=resolveAlias(value,aliases);
      const containsField=Boolean(containmentOf(d,maps)?.[field]);
      if(target&&target!==d.id)result.push({source:d.id,target,field,contains:containsField});
    });
  }));
  return result;
}
export function hierarchy(documents,maps) {
  const links=relationships(documents,maps),parents={},byId=Object.fromEntries(documents.map(d=>[d.id,d]));
  const priority={BoardDoc:0,RoutineDoc:1,TaskDoc:2,ChecklistDoc:3};
  const isContainment=e=>Boolean(containmentOf(byId[e.source],maps)?.[e.field]);
  links.filter(isContainment).sort((a,b)=>(priority[byId[a.source].model_name]??4)-(priority[byId[b.source].model_name]??4)).forEach(e=>{
    if(parents[e.target])return;
    let current=e.source;
    while(current&&current!==e.target)current=parents[current]?.source;
    if(current===e.target)return;
    parents[e.target]=e;
  });
  return {parents,links};
}
export function childOptions(parent, models) {
  const available=new Set(models.map(m=>m.id));
  const byId=Object.fromEntries(models.map(m=>[m.id,m]));
  const fields=new Set(byId[parent.model_name]?.fields.map(f=>f.name)||[]);
  const declared=byId[parent.model_name]?.containment;
  // {} vacío es truthy en JS: solo cuenta declaraciones con contenido.
  const table=declared&&Object.keys(declared).length?Object.entries(declared):Object.entries(CONTAINMENT[parent.model_name]||{});
  return table.flatMap(([field,types])=>fields.has(field)?types.filter(t=>available.has(t)).map(model=>({field,model})):[]);
}
export function appendChild(documents,parentId,child,field) {
  return [...documents.map(d=>d.id===parentId?{...d,payload:{...d.payload,[field]:[...new Set([...(d.payload[field]||[]),child.id])]}}:d),child];
}
export function removeDocument(documents,id) {
  const removed=documents.find(d=>d.id===id),aliases=new Set([id,removed?.path,removed?.payload.id].filter(Boolean));
  const matchesRemoved=v=>typeof v==='string'&&(aliases.has(v)||v.split('/').pop()?.replace(/\.md$/,'')===id||localIdOf(v)===id);
  const removedIds=new Set([id]);
  documents.filter(d=>d.model_name==='EdgeDoc'&&(matchesRemoved(d.payload.source)||matchesRemoved(d.payload.target))).forEach(d=>{
    removedIds.add(d.id);[d.id,d.path,d.payload.id].filter(Boolean).forEach(a=>aliases.add(a));
  });
  // Remove dangling references, but retain child documents when removing a container.
  return documents.filter(d=>!removedIds.has(d.id)).map(d=>({...d,payload:Object.fromEntries(Object.entries(d.payload).map(([key,value])=>{
    if(!REFERENCE_FIELDS.has(key))return [key,value];
    const matches=v=>typeof v==='string'&&(aliases.has(v)||v.split('/').pop()?.replace(/\.md$/,'')===id||localIdOf(v)===id);
    return [key,Array.isArray(value)?value.filter(v=>!matches(v)):matches(value)?'':value];
  }))}));
}
