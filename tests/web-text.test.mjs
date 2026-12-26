import test from 'node:test';import assert from 'node:assert/strict';
import {sentences,resample,loudness} from '../web-text.mjs';
test('sentences keep titles, initials and abbreviations',()=>{
  assert.deepEqual(sentences('Hola. ¿Cómo está el Dr. Pérez? Bien.'),['Hola.','¿Cómo está el Dr. Pérez?','Bien.']);
  assert.deepEqual(sentences('Llegó a las 5 p. m. y se fue. Fin'),['Llegó a las 5 p. m. y se fue.','Fin']);
  assert.deepEqual(sentences('J. Pérez vino.\nOtra línea'),['J. Pérez vino.','Otra línea']);assert.deepEqual(sentences('  '),[]);
});
test('audio is reduced to 16 kHz without changing its level',()=>{const x=new Float32Array(48000).fill(.5),y=resample(x,48000);assert.equal(y.length,16000);assert.ok(Math.abs(loudness(y)-.5)<1e-6);assert.equal(resample(x,16000),x);assert.equal(loudness(new Float32Array(0)),0)});
