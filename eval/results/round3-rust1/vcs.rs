use std::collections::BTreeMap;
use std::io::{self, BufRead, Write};

type Files = BTreeMap<String, String>;

struct Commit {
    parent: Option<usize>,
    files: Files,
}

struct Repo {
    commits: Vec<Commit>,
    branches: BTreeMap<String, usize>,
    cur: String,
    work: Files,
}

impl Repo {
    fn branch_commit(&self) -> usize {
        self.branches[&self.cur]
    }

    // the commit and all its ancestors, nearest first, down to commit 0
    fn history(&self, c: usize) -> Vec<usize> {
        let mut out = vec![c];
        let mut cur = c;
        while let Some(p) = self.commits[cur].parent {
            out.push(p);
            cur = p;
        }
        out
    }
}

fn main() {
    let stdin = io::stdin();
    let stdout = io::stdout();
    let mut out = io::BufWriter::new(stdout.lock());
    let mut branches = BTreeMap::new();
    branches.insert("main".to_string(), 0usize);
    let mut repo = Repo {
        commits: vec![Commit { parent: None, files: BTreeMap::new() }],
        branches,
        cur: "main".to_string(),
        work: BTreeMap::new(),
    };

    for line in stdin.lock().lines() {
        let line = line.unwrap();
        let line = line.trim();
        if line.is_empty() {
            continue;
        }
        let (cmd, rest) = match line.split_once(' ') {
            Some((c, r)) => (c, r.trim()),
            None => (line, ""),
        };
        match cmd {
            "set" => {
                if let Some((file, value)) = rest.split_once(' ') {
                    repo.work.insert(file.to_string(), value.trim().to_string());
                }
            }
            "rm" => {
                if repo.work.remove(rest).is_none() {
                    writeln!(out, "no file {}", rest).unwrap();
                }
            }
            "commit" => {
                let bc = repo.branch_commit();
                if repo.work == repo.commits[bc].files {
                    writeln!(out, "nothing to commit").unwrap();
                } else {
                    let n = repo.commits.len();
                    repo.commits.push(Commit {
                        parent: Some(bc),
                        files: repo.work.clone(),
                    });
                    let cur = repo.cur.clone();
                    repo.branches.insert(cur.clone(), n);
                    writeln!(out, "commit {} on {}", n, cur).unwrap();
                }
            }
            "branch" => {
                if repo.branches.contains_key(rest) {
                    writeln!(out, "branch {} exists", rest).unwrap();
                } else {
                    let bc = repo.branch_commit();
                    repo.branches.insert(rest.to_string(), bc);
                }
            }
            "switch" => {
                if !repo.branches.contains_key(rest) {
                    writeln!(out, "no branch {}", rest).unwrap();
                } else if repo.work != repo.commits[repo.branch_commit()].files {
                    writeln!(out, "uncommitted changes").unwrap();
                } else {
                    let target = repo.branches[rest];
                    repo.cur = rest.to_string();
                    repo.work = repo.commits[target].files.clone();
                }
            }
            "status" => {
                let base = &repo.commits[repo.branch_commit()].files;
                let mut names: Vec<&String> = base.keys().chain(repo.work.keys()).collect();
                names.sort();
                names.dedup();
                let mut lines = Vec::new();
                for name in names {
                    match (base.get(name), repo.work.get(name)) {
                        (None, Some(_)) => lines.push(format!("A {}", name)),
                        (Some(_), None) => lines.push(format!("D {}", name)),
                        (Some(a), Some(b)) if a != b => lines.push(format!("M {}", name)),
                        _ => {}
                    }
                }
                if lines.is_empty() {
                    writeln!(out, "clean").unwrap();
                } else {
                    for l in lines {
                        writeln!(out, "{}", l).unwrap();
                    }
                }
            }
            "log" => {
                let h = repo.history(repo.branch_commit());
                let s: Vec<String> = h.iter().map(|x| x.to_string()).collect();
                writeln!(out, "{}", s.join(" ")).unwrap();
            }
            "cat" => {
                if repo.work.is_empty() {
                    writeln!(out, "empty").unwrap();
                } else {
                    let s: Vec<String> = repo.work.iter().map(|(k, v)| format!("{}={}", k, v)).collect();
                    writeln!(out, "{}", s.join(" ")).unwrap();
                }
            }
            "merge" => {
                if !repo.branches.contains_key(rest) {
                    writeln!(out, "no branch {}", rest).unwrap();
                    continue;
                }
                if repo.work != repo.commits[repo.branch_commit()].files {
                    writeln!(out, "uncommitted changes").unwrap();
                    continue;
                }
                let ours = repo.branch_commit();
                let theirs = repo.branches[rest];
                let our_hist = repo.history(ours);
                let their_hist = repo.history(theirs);
                if our_hist.contains(&theirs) {
                    writeln!(out, "up to date").unwrap();
                } else if their_hist.contains(&ours) {
                    let cur = repo.cur.clone();
                    repo.branches.insert(cur, theirs);
                    repo.work = repo.commits[theirs].files.clone();
                    writeln!(out, "fast-forward to {}", theirs).unwrap();
                } else {
                    // single-parent history: the nearest common ancestor is the highest-numbered one
                    let lca = their_hist
                        .iter()
                        .filter(|c| our_hist.contains(c))
                        .max()
                        .copied()
                        .unwrap_or(0);
                    let base = repo.commits[lca].files.clone();
                    let of = repo.commits[ours].files.clone();
                    let tf = repo.commits[theirs].files.clone();
                    let mut names: Vec<&String> = base.keys().chain(of.keys()).chain(tf.keys()).collect();
                    names.sort();
                    names.dedup();
                    let mut result: Files = BTreeMap::new();
                    let mut conflicts: Vec<String> = Vec::new();
                    for name in names {
                        let b = base.get(name);
                        let o = of.get(name);
                        let t = tf.get(name);
                        let chosen: Option<&String> = if o == t {
                            o
                        } else if o == b {
                            t
                        } else if t == b {
                            o
                        } else {
                            conflicts.push(name.clone());
                            continue;
                        };
                        if let Some(v) = chosen {
                            result.insert(name.clone(), v.clone());
                        }
                    }
                    if !conflicts.is_empty() {
                        writeln!(out, "conflict {}", conflicts.join(" ")).unwrap();
                    } else {
                        let n = repo.commits.len();
                        repo.commits.push(Commit {
                            parent: Some(ours),
                            files: result.clone(),
                        });
                        let cur = repo.cur.clone();
                        repo.branches.insert(cur, n);
                        repo.work = result;
                        writeln!(out, "merged as {}", n).unwrap();
                    }
                }
            }
            _ => {}
        }
    }
}
