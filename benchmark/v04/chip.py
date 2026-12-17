"""Expression simulator shared by the smoke test and verifier. Never import a submission."""
import ast
import base64
import io
import operator
import struct
import wave
from PIL import Image

BINARY = {ast.Add:operator.add, ast.Sub:operator.sub, ast.Mult:operator.mul,
          ast.Mod:operator.mod, ast.FloorDiv:operator.floordiv,
          ast.BitAnd:operator.and_, ast.BitOr:operator.or_, ast.BitXor:operator.xor}


def compile_chip(source):
    body = ast.parse(source).body
    if len(body)!=1 or not isinstance(body[0],ast.FunctionDef):
        raise ValueError("Expected one function")
    f = body[0]
    a = f.args
    if (f.name!="tick" or f.decorator_list or f.returns or a.posonlyargs or a.vararg or
            a.kwarg or a.kwonlyargs or a.defaults or [k.arg for k in a.args]!=["v","w","s"]
            or any(k.annotation for k in a.args) or len(f.body)!=1 or not isinstance(f.body[0],ast.Return)):
        raise ValueError("Invalid controller interface")
    instructions = []
    def emit(node):
        if isinstance(node,ast.Name) and node.id in ("v","w","s"):
            instructions.append(("input",("v","w","s").index(node.id)))
        elif isinstance(node,ast.Constant) and type(node.value) is int and 0<=node.value<=255:
            instructions.append(("constant",node.value))
        elif isinstance(node,ast.UnaryOp) and isinstance(node.op,ast.USub):
            emit(node.operand)
            instructions.append(("negate",None))
        elif isinstance(node,ast.BinOp) and type(node.op) in BINARY:
            emit(node.left)
            emit(node.right)
            instructions.append(("binary",BINARY[type(node.op)]))
        else:
            raise ValueError("Unsupported operation")
    emit(f.body[0].value)
    if sum(kind in ("binary","negate") for kind,_ in instructions)>96:
        raise ValueError("Oversized circuit")

    def tick(v,w,s):
        stack = []
        for kind,arg in instructions:
            if kind=="input":
                stack.append((v,w,s)[arg])
            elif kind=="constant":
                stack.append(arg)
            elif kind=="negate":
                stack[-1] = -stack[-1]
            else:
                right = stack.pop()
                stack[-1] = arg(stack[-1],right)
            if not -(1<<62)<=stack[-1]<(1<<62):
                raise ValueError("Overflow")
        return stack[0]
    return tick


def simulate(data,tick):
    m = data["modulus"]
    width = 4 if m==2 else m
    image = Image.open(io.BytesIO(base64.b64decode(data["png"])))
    with wave.open(io.BytesIO(base64.b64decode(data["wav"])),"rb") as f:
        samples = list(struct.iter_unpack("<hh",f.readframes(64)))
    reset = data["reset"]
    trajectory, response = [],[]
    state = reset
    for t,(left,right) in enumerate(samples):
        red,green,blue = image.getpixel((t%8,t//8))
        v = (red+green-blue+data["camera"])%width
        w = (left-right+data["microphone"])%width
        response.append(tick(v,w,reset)%m)
        state = tick(v,w,state)%m
        trajectory.append(state)
    return dict(response=response,trajectory=trajectory,
                sweep=[tick(*point)%m for point in data["sweep"]])
