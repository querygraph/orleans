"""orleans.py COUNTS ORLEANS: makes a copy of Orleans count, for tools/profile.sh.

COUNTS is the counts.rt that compiler.py leaves: the module that Rattle's patch gives its compiler. With it
ORLEANS_COUNTS=FILE has a run add its counts to FILE as it ends, and `orleans calls COUNTS OUT` and
`orleans functions COUNTS OUT` write those lines of a profile.
"""
import sys

counts, orleans = sys.argv[1:3]


def changed(text, *changes):
    for old, new in changes:
        if old not in text:
            sys.exit(f"there is no {old!r}")
        text = text.replace(old, new)
    return text


module = changed(
    open(counts).read(),
    ("const MOST_BLOCKS: usize = 4_000_000;", "const MOST_BLOCKS: usize = 400_000;"),
    ("[AtomicU8; 32_000_000] = [END; 32_000_000]", "[AtomicU8; 8_000_000] = [END; 8_000_000]"),
    ("const HOT_PERCENT: u64 = 70;", "const HOT_PERCENT: u64 = 90;"),
    ('"base::counts::"', '"orleans::counts::"'),
)
module += '''
/// Before the end of a run: adds its counts to the file.
#[inline(never)]
pub fn end() {
    if let Ok(path) = std::env::var("ORLEANS_COUNTS") {
        keep(&path, &with_earlier(&path, true));
    }
}

#[inline(never)]
pub fn leave(code: i32) -> ! {
    end();
    std::process::exit(code)
}

/// `calls COUNTS OUT` and `functions COUNTS OUT`.
#[inline(never)]
pub fn write(words: &[String]) -> bool {
    if words.len() != 3 || words[0] != "calls" && words[0] != "functions" {
        return false;
    }
    let counts = with_earlier(&words[1], false);
    let lines = if words[0] == "calls" { calls(&counts) } else { functions(&counts) };
    let mut text = String::new();
    for (_, line) in lines {
        text.push_str(&line);
        text.push('\\n');
    }
    if std::fs::write(words[2].as_str(), text).is_err() {
        eprintln!("can't write {}", words[2]);
        std::process::exit(2);
    }
    true
}
'''
open(f"{orleans}/cli/src/counts.rt", "w").write(module)

path = f"{orleans}/cli/src/main.rt"
main = open(path).read()
at = main.index("fn main() {\n")
start = '''fn main() {
    let words: Vec<String> = env::args().skip(1).collect();
    if !counts::write(&words) {
        run();
        counts::end();
    }
}

fn run() {
'''
head = changed(main[:at], ("use orleans_export::", "mod counts;\n\nuse orleans_export::"))
body = changed(main[at:], ("fn main() {\n", start), ("std::process::exit(", "counts::leave("))
open(path, "w").write(head + body)
