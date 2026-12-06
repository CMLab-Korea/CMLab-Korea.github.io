const test = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const path = require('node:path');
const network = require('../assets/js/research-network.js');

// Load the site's existing pure author helpers, without executing its DOM entry point.
const source = readFileSync(path.join(__dirname, '../assets/js/site.js'), 'utf8');
const definitions = ['authorNames', 'identityKey', 'identityNames']
  .map(name => source.match(new RegExp(`^  function ${name}\\(.*?^  }`, 'ms'))[0]);
const siteHelpers = Function(`${definitions.join('\n')}; return {authorNames, identityKey, identityNames};`)();

const institutions = {
  cau: {country:'KR'},
  paris: {country:'FR'},
  department: {canonical_organization:'paris'},
  company: {}
};
const collaborators = [
  {person:'External CAU', organization:'cau', category:'Academia', ongoing:true, aliases:['CAU Author']},
  {person:'French Author', organization:'department', category:'Academia'},
  {person:'Second French', organization:'paris', category:'Academia'},
  {person:'Industry Author', organization:'company', category:'Industry', affiliation_country:'US', author_name:'I. Author', exclude_paper_ids:[2]},
  {person:'Unknown Author', organization:'company', category:'Industry'},
  {person:'Jihyong Oh', organization:'cau', category:'Academia'},
  {person:'Lab Member', organization:'cau', category:'Academia'}
];
const papers = [
  {id:1, authors:'CAU Author*, French Author, Second French, I. Author, Jihyong Oh†', type:'Preprint', venue_short:'Manuscript'},
  {id:2, authors:'I. Author', type:'Conference', status:'Published'}
];

test('deduplicates across people, organization hierarchy and overlapping groups', () => {
  const {entries} = network.build(collaborators,institutions,[{name:'Lab Member'}],papers,siteHelpers);
  const data=network.snapshot(entries,new Date('2026-12-06T01:02:03Z'));
  assert.equal(data.total.collaborators,5);
  assert.equal(data.total.institutions,3);
  assert.equal(data.total.papers,1);
  assert.equal(data.total.activeCollaborators,1);
  assert.equal(data.total.activeInstitutions,1);
  assert.equal(data.total.manuscripts,1);
  assert.equal(data.types.Academia.papers,1);
  assert.equal(data.types.Industry.papers,1);
  assert.equal(data.regions.Domestic.papers,1);
  assert.equal(data.regions.International.papers,1);
  assert.equal(data.regions.International.institutions,2);
  assert.equal(data.regions.Unknown.collaborators,1);
  assert.equal(data.matrix.International.Academia.institutions,1);
  assert.match(network.summary(data,'en'), /1 unique collaborative papers/);
  assert.match(network.summary(data,'ko'), /고유 공동논문 1편/);
});

test('promotion changes status without changing publication identity', () => {
  const promoted = {...papers[0], type:'Conference', status:'Accepted', venue_short:'AAAI'};
  const make = paper => network.snapshot(network.build(collaborators,institutions,[],[paper],siteHelpers).entries).total;
  assert.equal(make({...papers[0], venue_short:'Preprint'}).preprints,1);
  assert.equal(make(promoted).papers,1);
  assert.equal(make(promoted).accepted,1);
  assert.equal(make({...promoted,status:'Under Review'}).accepted,0);
});

test('ambiguous aliases are reported without guessing which person wrote the paper', () => {
  const duplicateAlias = {...collaborators[0], person:'Another Author'};
  const result = network.build([...collaborators,duplicateAlias],institutions,[],papers,siteHelpers);
  assert.deepEqual(result.ambiguousNames,['cauauthor']);
  assert.equal(result.entries[0].papers.size,0);
});

test('supports hundreds of entries and verifies the real I-INR mapping', () => {
  const roster=Array.from({length:300},(_,i)=>({person:`Author ${i}`,organization:'cau',category:'Academia'}));
  const output=network.build(roster,institutions,[],[{id:1,authors:'Author 99, Author 299'}],siteHelpers);
  assert.equal(output.entries.length,300);
  assert.equal(network.snapshot(output.entries).total.papers,1);
  const real=network.build(require('../data/collaborators.json'),require('../data/institutions.json'),
    require('../data/people.json'),require('../data/publications.json'),siteHelpers);
  const enzo=real.entries.find(entry=>entry.person.person==='Enzo Tartaglione');
  assert.ok(enzo.papers.has(13));
  assert.equal(enzo.institution,'telecom-paris');
  assert.equal(enzo.country,'FR');
  assert.equal(enzo.person.ongoing,undefined);
  assert.deepEqual(real.ambiguousNames,[]);
});

test('exports catalog coverage and deduplicated evidence IDs from the same snapshot', () => {
  const catalog = [...papers, {id:2, authors:'I. Author', type:'Conference', status:'Published'}];
  const {entries} = network.build(collaborators,institutions,[],catalog,siteHelpers);
  const data=network.snapshot(entries,new Date('2026-12-06T01:02:03Z'),catalog);
  assert.deepEqual(data.coverage.papers,{numerator:1,denominator:2,percent:50});
  assert.deepEqual(data.coverage.early,{numerator:1,denominator:1,percent:100});
  assert.deepEqual(data.total.publicationIds,[1]);
  assert.deepEqual(data.total.institutionIds,['cau','company','paris']);
  assert.match(data.sources.publications,/publications\.json$/);
  assert.match(network.summary(data,'en'), /1 \/ 2 \(50\.0%\)/);
  assert.match(network.summary(data,'ko'), /1 \/ 2 \(50\.0%\)/);
  assert.match(network.figure(data), /Catalog coverage  1 \/ 2 \(50\.0%\)/);
});
