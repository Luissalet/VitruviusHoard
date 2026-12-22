// What the code checker says, in the language of the interface. The server writes it in English, which is what agents read.
import type { Lang } from "./i18n";

const CODES: Record<string, { en: string; es: string }> = {
  unknown_attribute: { en: "does not exist", es: "no existe" },
  unknown_module: { en: "unknown module", es: "módulo desconocido" },
  unexpected_keyword: { en: "unexpected argument", es: "argumento no admitido" },
  too_many_positional: { en: "too many arguments", es: "demasiados argumentos" },
  missing_required: { en: "missing argument", es: "falta un argumento" },
  deprecated: { en: "deprecated", es: "obsoleto" },
};

const library = (name: string) => name.replace(/^Python (\S+) stdlib$/, "la biblioteca estándar de Python $1");
const instance = (what: string) => (what ? "una instancia de " : "");

const SPANISH: [RegExp, (...found: string[]) => string][] = [
  [/^'(.+?)' does not exist on (an instance of )?'(.+?)': the class does not define it and its base '(.+?)' in (.+) has no such member\.$/, (name, what, owner, base, lib) => `«${name}» no existe en ${instance(what)}«${owner}»: la clase no lo define y su base «${base}», en ${library(lib)}, tampoco.`],
  [/^'(.+?)' does not exist on (an instance of )?'(.+?)' in (.+)\.$/, (name, what, owner, lib) => `«${name}» no existe en ${instance(what)}«${owner}», en ${library(lib)}.`],
  [/^'(.+?)' is not a declared member of (an instance of )?'(.+?)' in (.+?); .+$/, (name, what, owner, lib) => `«${name}» no está declarado en ${instance(what)}«${owner}», en ${library(lib)}; solo funciona si se crea al ejecutar.`],
  [/^'(.+?)' is not defined by '(.+?)' nor declared by its base '(.+?)' in (.+?); .+$/, (name, owner, base, lib) => `«${name}» no está en «${owner}» ni en su base «${base}», en ${library(lib)}; solo funciona si la base lo crea al ejecutar.`],
  [/^'(.+?)' does not exist in (.+) \('(.+?)' is not a submodule or member of '(.+?)'\)\.$/, (name, lib, piece, parent) => `«${name}» no existe en ${library(lib)}: «${piece}» no es un submódulo ni un miembro de «${parent}».`],
  [/^'(.+?)' cannot be imported from '(.+?)' in (.+?)( \(the module resolves .+\))?\.$/, (name, module, lib, unsure) => `«${name}» no se puede importar de «${module}», en ${library(lib)}${unsure ? "; el módulo crea algunos nombres al ejecutarse, así que no es seguro" : ""}.`],
  [/^'(.+?)' is deprecated\.$/, (name) => `«${name}» está obsoleto.`],
  [/^'(.+?)' is a positional-only parameter of (.+) \((.+)\); pass it by position\.$/, (name, where, lib) => `«${name}» solo se admite por posición en ${where}, en ${library(lib)}.`],
  [/^(.+) \((.+)\) takes at most (\d+) positional argument\(s\), (\d+) given\.$/, (where, lib, most, given) => `${where}, en ${library(lib)}, admite como máximo ${most} por posición y recibe ${given}.`],
  [/^(.+) \((.+)\) is missing required argument\(s\): (.+)\.$/, (where, lib, names) => `A ${where}, en ${library(lib)}, le falta: ${names}.`],
  [/^'(.+?)' is not a parameter of (.+) \((.+)\)\.$/, (name, where, lib) => `«${name}» no es un parámetro de ${where}, en ${library(lib)}.`],
  [/^'(.+?)' is not exported by '(.+?)' (.+?); it is exported by '(.+?)'\.$/, (name, pkg, version, other) => `«${pkg}» ${version} no exporta «${name}»; lo exporta «${other}».`],
  [/^'(.+?)' is not exported by '(.+?)' (.+)\.$/, (name, pkg, version) => `«${pkg}» ${version} no exporta «${name}».`],
];

export function findingKind(lang: Lang, code: string): string {
  return CODES[code]?.[lang] ?? code;
}

/** The message of a finding. A message with no Spanish form, such as a library's own deprecation note, stays as it is. */
export function findingText(lang: Lang, message: string): string {
  if (lang !== "es") return message;
  for (const [pattern, say] of SPANISH) {
    const found = message.match(pattern);
    if (found) return say(...found.slice(1).map((piece) => piece ?? ""));
  }
  return message;
}
