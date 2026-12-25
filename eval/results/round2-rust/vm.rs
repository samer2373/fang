use std::io::{self, Read, Write};

const MOD: i128 = 1000003;

#[derive(Clone, Copy)]
enum Op {
    Push(i64),
    Pop,
    Dup,
    Swap,
    Add,
    Sub,
    Mul,
    Print,
    Jmp(usize),
    Jz(usize),
    Nop,
}

fn main() {
    let mut input = String::new();
    io::stdin().read_to_string(&mut input).unwrap();

    let mut prog: Vec<Op> = Vec::new();
    for line in input.lines() {
        let t: Vec<&str> = line.split_whitespace().collect();
        if t.is_empty() {
            continue;
        }
        let op = match t[0] {
            "push" => Op::Push(t[1].parse().unwrap()),
            "pop" => Op::Pop,
            "dup" => Op::Dup,
            "swap" => Op::Swap,
            "add" => Op::Add,
            "sub" => Op::Sub,
            "mul" => Op::Mul,
            "print" => Op::Print,
            "jmp" => Op::Jmp(t[1].parse().unwrap()),
            "jz" => Op::Jz(t[1].parse().unwrap()),
            _ => Op::Nop,
        };
        prog.push(op);
    }

    let n = prog.len();
    let mut stack: Vec<i64> = Vec::new();
    let mut out = String::new();
    let mut pc: usize = 0;
    let mut steps: usize = 0;

    loop {
        if pc >= n {
            break;
        }
        if steps == 10000 {
            out.push_str("LIMIT\n");
            break;
        }
        steps += 1;
        match prog[pc] {
            Op::Push(v) => {
                stack.push(v);
                pc += 1;
            }
            Op::Pop => {
                if stack.len() < 1 {
                    out.push_str("UNDERFLOW\n");
                    break;
                }
                stack.pop();
                pc += 1;
            }
            Op::Dup => {
                if stack.len() < 1 {
                    out.push_str("UNDERFLOW\n");
                    break;
                }
                let top = stack[stack.len() - 1];
                stack.push(top);
                pc += 1;
            }
            Op::Swap => {
                if stack.len() < 2 {
                    out.push_str("UNDERFLOW\n");
                    break;
                }
                let l = stack.len();
                stack.swap(l - 1, l - 2);
                pc += 1;
            }
            Op::Add | Op::Sub | Op::Mul => {
                if stack.len() < 2 {
                    out.push_str("UNDERFLOW\n");
                    break;
                }
                let y = stack.pop().unwrap() as i128;
                let x = stack.pop().unwrap() as i128;
                let r = match prog[pc] {
                    Op::Add => x + y,
                    Op::Sub => x - y,
                    _ => x * y,
                };
                stack.push(r.rem_euclid(MOD) as i64);
                pc += 1;
            }
            Op::Print => {
                if stack.len() < 1 {
                    out.push_str("UNDERFLOW\n");
                    break;
                }
                let v = stack.pop().unwrap();
                out.push_str(&format!("{}\n", v));
                pc += 1;
            }
            Op::Jmp(i) => {
                pc = i;
            }
            Op::Jz(i) => {
                if stack.len() < 1 {
                    out.push_str("UNDERFLOW\n");
                    break;
                }
                let v = stack.pop().unwrap();
                if v == 0 {
                    pc = i;
                } else {
                    pc += 1;
                }
            }
            Op::Nop => {
                pc += 1;
            }
        }
    }

    io::stdout().write_all(out.as_bytes()).unwrap();
}
