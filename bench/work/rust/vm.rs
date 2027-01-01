use std::collections::HashMap;

#[derive(Clone, PartialEq)]
enum Token<'a> { Num(i64), Name(&'a str), Sign(&'a str), End }

enum Expr { Num(i64), Var(usize), At(usize, Box<Expr>), Binary(Op, Box<Expr>, Box<Expr>) }
enum Stmt { Set(usize, Expr), Put(usize, Expr, Expr), Array(usize, Expr), While(Expr, Vec<Stmt>), If(Expr, Vec<Stmt>, Vec<Stmt>), Print(Expr) }
#[derive(Clone, Copy)]
enum Op { Push(i64), Load(usize), Store(usize), Get(usize), Put(usize), Make(usize), Add, Sub, Mul, Div, Rem, Less, Equal, Jump(usize), JumpIfNot(usize), Print, Halt }

fn tokens(src: &str) -> Vec<Token<'_>> {
    let s = src.as_bytes();
    let mut out = Vec::new();
    let mut i = 0;
    while i < s.len() {
        let c = s[i];
        let from = i;
        if c.is_ascii_whitespace() {
            i += 1;
        } else if c.is_ascii_digit() {
            while i < s.len() && s[i].is_ascii_digit() { i += 1; }
            out.push(Token::Num(src[from..i].parse().unwrap()));
        } else if c.is_ascii_alphabetic() {
            while i < s.len() && s[i].is_ascii_alphanumeric() { i += 1; }
            out.push(Token::Name(&src[from..i]));
        } else {
            i += if c == b'=' && s.get(i + 1) == Some(&b'=') { 2 } else { 1 };
            out.push(Token::Sign(&src[from..i]));
        }
    }
    out.push(Token::End);
    out
}

struct Parser<'a> { toks: Vec<Token<'a>>, at: usize, names: HashMap<&'a str, usize> }

impl<'a> Parser<'a> {
    fn take(&mut self) -> Token<'a> {
        self.at += 1;
        self.toks[self.at - 1].clone()
    }
    fn accept(&mut self, s: &str) -> bool {
        let yes = self.toks[self.at] == Token::Sign(s);
        if yes { self.at += 1; }
        yes
    }
    fn expect(&mut self, s: &str) {
        if !self.accept(s) { panic!("expected {s} at token {}", self.at); }
    }
    fn slot(&mut self, name: &'a str) -> usize {
        let n = self.names.len();
        *self.names.entry(name).or_insert(n)
    }
    fn atom(&mut self) -> Expr {
        match self.take() {
            Token::Num(n) => Expr::Num(n),
            Token::Name(name) => {
                let v = self.slot(name);
                if !self.accept("[") { return Expr::Var(v); }
                let i = self.expr();
                self.expect("]");
                Expr::At(v, Box::new(i))
            }
            Token::Sign("(") => {
                let e = self.expr();
                self.expect(")");
                e
            }
            _ => panic!("expected a value at token {}", self.at),
        }
    }
    fn product(&mut self) -> Expr {
        let mut e = self.atom();
        loop {
            let op = if self.accept("*") { Op::Mul } else if self.accept("/") { Op::Div } else if self.accept("%") { Op::Rem } else { return e };
            e = Expr::Binary(op, Box::new(e), Box::new(self.atom()));
        }
    }
    fn sum(&mut self) -> Expr {
        let mut e = self.product();
        loop {
            let op = if self.accept("+") { Op::Add } else if self.accept("-") { Op::Sub } else { return e };
            e = Expr::Binary(op, Box::new(e), Box::new(self.product()));
        }
    }
    fn expr(&mut self) -> Expr {
        let e = self.sum();
        let op = if self.accept("<") { Op::Less } else if self.accept("==") { Op::Equal } else { return e };
        Expr::Binary(op, Box::new(e), Box::new(self.sum()))
    }
    fn block(&mut self) -> Vec<Stmt> {
        let mut out = Vec::new();
        self.expect("{");
        while !self.accept("}") { out.push(self.stmt()); }
        out
    }
    fn stmt(&mut self) -> Stmt {
        let Token::Name(word) = self.take() else { panic!("expected a statement at token {}", self.at) };
        match word {
            "while" => {
                let c = self.expr();
                return Stmt::While(c, self.block());
            }
            "if" => {
                let c = self.expr();
                let yes = self.block();
                if self.toks[self.at] != Token::Name("else") { return Stmt::If(c, yes, Vec::new()); }
                self.at += 1;
                return Stmt::If(c, yes, self.block());
            }
            "print" => {
                let e = self.expr();
                self.expect(";");
                return Stmt::Print(e);
            }
            "array" => {
                let Token::Name(name) = self.take() else { panic!("expected a name at token {}", self.at) };
                let v = self.slot(name);
                let size = self.expr();
                self.expect(";");
                return Stmt::Array(v, size);
            }
            _ => {}
        }
        let v = self.slot(word);
        if self.accept("[") {
            let i = self.expr();
            self.expect("]");
            self.expect("=");
            let e = self.expr();
            self.expect(";");
            return Stmt::Put(v, i, e);
        }
        self.expect("=");
        let e = self.expr();
        self.expect(";");
        Stmt::Set(v, e)
    }
}

fn emit_expr(code: &mut Vec<Op>, e: &Expr) {
    match e {
        Expr::Num(n) => code.push(Op::Push(*n)),
        Expr::Var(v) => code.push(Op::Load(*v)),
        Expr::At(v, i) => {
            emit_expr(code, i);
            code.push(Op::Get(*v));
        }
        Expr::Binary(op, a, b) => {
            emit_expr(code, a);
            emit_expr(code, b);
            code.push(*op);
        }
    }
}
fn emit(code: &mut Vec<Op>, body: &[Stmt]) {
    for s in body {
        match s {
            Stmt::Set(v, e) => {
                emit_expr(code, e);
                code.push(Op::Store(*v));
            }
            Stmt::Put(v, i, e) => {
                emit_expr(code, i);
                emit_expr(code, e);
                code.push(Op::Put(*v));
            }
            Stmt::Array(v, size) => {
                emit_expr(code, size);
                code.push(Op::Make(*v));
            }
            Stmt::While(c, inner) => {
                let top = code.len();
                emit_expr(code, c);
                let out = code.len();
                code.push(Op::Halt);
                emit(code, inner);
                code.push(Op::Jump(top));
                code[out] = Op::JumpIfNot(code.len());
            }
            Stmt::If(c, yes, no) => {
                emit_expr(code, c);
                let skip = code.len();
                code.push(Op::Halt);
                emit(code, yes);
                let end = code.len();
                code.push(Op::Halt);
                code[skip] = Op::JumpIfNot(code.len());
                emit(code, no);
                code[end] = Op::Jump(code.len());
            }
            Stmt::Print(e) => {
                emit_expr(code, e);
                code.push(Op::Print);
            }
        }
    }
}

fn run(code: &[Op], slots: usize) {
    let mut vars = vec![0i64; slots];
    let mut arrays: Vec<Vec<i64>> = vec![Vec::new(); slots];
    let mut stack = [0i64; 256];
    let mut sp = 0;
    let mut pc = 0;
    macro_rules! binary {
        ($f:expr) => {{
            sp -= 1;
            stack[sp - 1] = $f(stack[sp - 1], stack[sp]);
        }};
    }
    loop {
        let op = code[pc];
        pc += 1;
        match op {
            Op::Push(n) => {
                stack[sp] = n;
                sp += 1;
            }
            Op::Load(v) => {
                stack[sp] = vars[v];
                sp += 1;
            }
            Op::Store(v) => {
                sp -= 1;
                vars[v] = stack[sp];
            }
            Op::Get(v) => stack[sp - 1] = arrays[v][stack[sp - 1] as usize],
            Op::Put(v) => {
                sp -= 2;
                arrays[v][stack[sp] as usize] = stack[sp + 1];
            }
            Op::Make(v) => {
                sp -= 1;
                arrays[v] = vec![0; stack[sp] as usize];
            }
            Op::Add => binary!(|a, b| a + b),
            Op::Sub => binary!(|a, b| a - b),
            Op::Mul => binary!(|a, b| a * b),
            Op::Div => binary!(|a, b| a / b),
            Op::Rem => binary!(|a, b| a % b),
            Op::Less => binary!(|a, b| (a < b) as i64),
            Op::Equal => binary!(|a, b| (a == b) as i64),
            Op::Jump(to) => pc = to,
            Op::JumpIfNot(to) => {
                sp -= 1;
                if stack[sp] == 0 { pc = to; }
            }
            Op::Print => {
                sp -= 1;
                println!("{}", stack[sp]);
            }
            Op::Halt => return,
        }
    }
}

const SOURCE: &str = r#"
n = 3000000;
array composite n;
i = 2; count = 0;
while i < n {
    if composite[i] == 0 {
        count = count + 1;
        j = i * i;
        while j < n { composite[j] = 1; j = j + i; }
    }
    i = i + 1;
}
print count;
k = 1; best = 0; longest = 0;
while k < 200000 {
    x = k; steps = 0;
    while 1 < x {
        if x % 2 == 0 { x = x / 2; } else { x = 3 * x + 1; }
        steps = steps + 1;
    }
    if longest < steps { longest = steps; best = k; }
    k = k + 1;
}
print best; print longest;
"#;

fn main() {
    let mut p = Parser { toks: tokens(SOURCE), at: 0, names: HashMap::new() };
    let mut program = Vec::new();
    while p.toks[p.at] != Token::End { program.push(p.stmt()); }
    let mut code = Vec::new();
    emit(&mut code, &program);
    code.push(Op::Halt);
    println!("{}", code.len());
    run(&code, p.names.len());
}
