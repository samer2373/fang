use std::collections::{BTreeMap, BTreeSet, HashMap};
use std::io::{self, BufRead, Write};

type Files = BTreeMap<String, String>;

struct Commit {
    parent: Option<usize>,
    files: Files,
}

struct Repo {
    commits: Vec<Commit>,
    branches: HashMap<String, usize>,
    current: String,
    working: Files,
}

impl Repo {
    fn new() -> Repo {
        let mut branches = HashMap::new();
        branches.insert("main".to_string(), 0);
        Repo {
            commits: vec![Commit { parent: None, files: BTreeMap::new() }],
            branches,
            current: "main".to_string(),
            working: BTreeMap::new(),
        }
    }

    fn head(&self) -> usize {
        self.branches[&self.current]
    }

    // Commit ids from `c` down to the root, following parents.
    fn chain(&self, c: usize) -> Vec<usize> {
        let mut v = vec![c];
        let mut cur = c;
        while let Some(p) = self.commits[cur].parent {
            v.push(p);
            cur = p;
        }
        v
    }

    fn do_commit(&mut self, out: &mut String) {
        let head = self.head();
        if self.working == self.commits[head].files {
            out.push_str("nothing to commit\n");
            return;
        }
        let id = self.commits.len();
        self.commits.push(Commit {
            parent: Some(head),
            files: self.working.clone(),
        });
        self.branches.insert(self.current.clone(), id);
        out.push_str(&format!("commit {} on {}\n", id, self.current));
    }

    fn switch(&mut self, name: &str, out: &mut String) {
        let target = match self.branches.get(name) {
            Some(&t) => t,
            None => {
                out.push_str(&format!("no branch {}\n", name));
                return;
            }
        };
        if self.working != self.commits[self.head()].files {
            out.push_str("uncommitted changes\n");
            return;
        }
        self.current = name.to_string();
        self.working = self.commits[target].files.clone();
    }

    fn status(&self, out: &mut String) {
        let base = &self.commits[self.head()].files;
        let mut names: BTreeSet<&String> = BTreeSet::new();
        names.extend(base.keys());
        names.extend(self.working.keys());
        let mut any = false;
        for name in names {
            match (base.get(name), self.working.get(name)) {
                (None, Some(_)) => out.push_str(&format!("A {}\n", name)),
                (Some(_), None) => out.push_str(&format!("D {}\n", name)),
                (Some(a), Some(b)) if a != b => out.push_str(&format!("M {}\n", name)),
                _ => continue,
            }
            any = true;
        }
        if !any {
            out.push_str("clean\n");
        }
    }

    fn merge(&mut self, name: &str, out: &mut String) {
        let other = match self.branches.get(name) {
            Some(&t) => t,
            None => {
                out.push_str(&format!("no branch {}\n", name));
                return;
            }
        };
        if self.working != self.commits[self.head()].files {
            out.push_str("uncommitted changes\n");
            return;
        }
        let ours = self.head();
        let our_chain = self.chain(ours);
        if our_chain.contains(&other) {
            out.push_str("up to date\n");
            return;
        }
        let their_chain = self.chain(other);
        if their_chain.contains(&ours) {
            // fast-forward
            self.branches.insert(self.current.clone(), other);
            self.working = self.commits[other].files.clone();
            out.push_str(&format!("fast-forward to {}\n", other));
            return;
        }
        // nearest common ancestor: first commit on their chain that is ours
        let base = *their_chain
            .iter()
            .find(|c| our_chain.contains(c))
            .unwrap();
        let base_files = self.commits[base].files.clone();
        let our_files = self.commits[ours].files.clone();
        let their_files = self.commits[other].files.clone();

        let mut names: BTreeSet<&String> = BTreeSet::new();
        names.extend(base_files.keys());
        names.extend(our_files.keys());
        names.extend(their_files.keys());

        let mut merged: Files = BTreeMap::new();
        let mut conflicts: Vec<String> = Vec::new();
        for name in names {
            let b = base_files.get(name);
            let o = our_files.get(name);
            let t = their_files.get(name);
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
                merged.insert(name.clone(), v.clone());
            }
        }
        if !conflicts.is_empty() {
            out.push_str(&format!("conflict {}\n", conflicts.join(" ")));
            return;
        }
        let id = self.commits.len();
        self.commits.push(Commit {
            parent: Some(ours),
            files: merged.clone(),
        });
        self.branches.insert(self.current.clone(), id);
        self.working = merged;
        out.push_str(&format!("merged as {}\n", id));
    }
}

fn main() {
    let stdin = io::stdin();
    let mut repo = Repo::new();
    let mut out = String::new();
    for line in stdin.lock().lines() {
        let line = line.unwrap();
        let line = line.trim_end_matches('\r');
        let (cmd, rest) = match line.find(' ') {
            Some(i) => (&line[..i], &line[i + 1..]),
            None => (line, ""),
        };
        match cmd {
            "set" => {
                let (file, value) = match rest.find(' ') {
                    Some(i) => (&rest[..i], &rest[i + 1..]),
                    None => (rest, ""),
                };
                repo.working.insert(file.to_string(), value.to_string());
            }
            "rm" => {
                if repo.working.remove(rest).is_none() {
                    out.push_str(&format!("no file {}\n", rest));
                }
            }
            "commit" => repo.do_commit(&mut out),
            "branch" => {
                if repo.branches.contains_key(rest) {
                    out.push_str(&format!("branch {} exists\n", rest));
                } else {
                    let h = repo.head();
                    repo.branches.insert(rest.to_string(), h);
                }
            }
            "switch" => repo.switch(rest, &mut out),
            "status" => repo.status(&mut out),
            "log" => {
                let ids: Vec<String> = repo.chain(repo.head()).iter().map(|c| c.to_string()).collect();
                out.push_str(&ids.join(" "));
                out.push('\n');
            }
            "cat" => {
                if repo.working.is_empty() {
                    out.push_str("empty\n");
                } else {
                    let parts: Vec<String> = repo
                        .working
                        .iter()
                        .map(|(f, v)| format!("{}={}", f, v))
                        .collect();
                    out.push_str(&parts.join(" "));
                    out.push('\n');
                }
            }
            "merge" => repo.merge(rest, &mut out),
            _ => {}
        }
    }
    io::stdout().write_all(out.as_bytes()).unwrap();
}
