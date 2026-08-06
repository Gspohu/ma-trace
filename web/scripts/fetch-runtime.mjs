// Pulls the python runtime the browser will load, into static/. Everything is served
// from our own origin : a page that depends on a cdn stops working the day it moves
import { createHash } from "node:crypto";
import { createReadStream, createWriteStream } from "node:fs";
import { mkdir, readFile, readdir, rename, stat, unlink, writeFile } from "node:fs/promises";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { Readable } from "node:stream";
import { pipeline } from "node:stream/promises";

const HERE = dirname(fileURLToPath(import.meta.url));
const TARGET = resolve(HERE, "..", "static", "runtime");

// Urls and sha256 of each fichier. defusedxml isn't in the distribution, taken from pypi
const SOURCES = JSON.parse(await readFile(join(HERE, "runtime.sources.json"), "utf-8"));

const VERSION = SOURCES.version;
const BASE = SOURCES.distribution;
const RUNTIME = SOURCES.runtime;
const PYPI = SOURCES.elsewhere;
const HASHES = SOURCES.sha256 ?? {};


async function sha256Of(path)
{
    const digest = createHash("sha256");
    await pipeline(createReadStream(path), digest);
    return digest.digest("hex");
}


async function grab(url, into, expected)
{
    const answer = await fetch(url);
    if (!answer.ok)
    {
        throw new Error(`${url} a repondu ${answer.status}`);
    }

    const tmp = `${into}.tmp`;
    await pipeline(Readable.fromWeb(answer.body), createWriteStream(tmp));
    const actual = await sha256Of(tmp);
    if (expected && actual !== expected)
    {
        await unlink(tmp);
        throw new Error(`empreinte sha256 inattendue pour ${into} : ${actual}`);
    }

    await rename(tmp, into);
}


async function alreadyThere(path, expected)
{
    try
    {
        const info = await stat(path);
        if (info.size === 0)
        {
            return false;
        }
        if (expected)
        {
            return (await sha256Of(path)) === expected;
        }
        return true;
    }
    catch
    {
        return false;
    }
}


await mkdir(TARGET, { recursive: true });

const shopping = RUNTIME.map(name =>
{
    return [name, BASE + name];
}).concat(Object.entries(PYPI));

const results = await Promise.all(shopping.map(async ([name, url]) =>
{
    const into = join(TARGET, name);
    const expected = HASHES[name];
    if (await alreadyThere(into, expected))
    {
        return false;
    }

    await grab(url, into, expected);
    console.log(`  ${name}`);
    return true;
}));

const fetched = results.filter(Boolean).length;

// The loader reads this, it carries no 2nd copy of the file names
const found = await readdir(TARGET);
const wheels = found.filter(name =>
{
    return name.endsWith(".whl");
});
wheels.sort();
await writeFile(join(TARGET, "wheels.json"),
                JSON.stringify({ version: VERSION, wheels }, null, 2));

const sizes = await Promise.all(found.map(async name =>
{
    return (await stat(join(TARGET, name))).size;
}));

const total = sizes.reduce((sum, size) =>
{
    return sum + size;
}, 0);

console.log(`runtime : ${fetched} fichiers recuperes, ${(total / 1048576).toFixed(1)} Mo au total`);
