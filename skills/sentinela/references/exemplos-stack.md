# Exemplos por stack

Os exemplos das skills usam sobretudo Python e Go. Aqui estão os equivalentes em Node/TypeScript e Java/Spring para os padrões mais frequentes. Leia só a seção da stack do projeto.

## Node / TypeScript

**SQL injection**
```ts
await db.query(`SELECT * FROM cameras WHERE nome = '${nome}'`);       // vulnerável
await db.query("SELECT * FROM cameras WHERE nome = $1", [nome]);      // pg
await prisma.$queryRawUnsafe(`... ${nome}`);                          // vulnerável
await prisma.$queryRaw`SELECT * FROM cameras WHERE nome = ${nome}`;   // parametrizado
```

**NoSQL injection (Mongo)**
```ts
User.findOne({ email: req.body.email, senha: req.body.senha });  // aceita {"$ne": null}
const { email } = z.object({ email: z.string().email() }).parse(req.body); // tipo escalar validado
mongoose.set("sanitizeFilter", true);
```

**IDOR**
```ts
app.get("/cameras/:id", auth, async (req, res) => {
  const cam = await repo.findById(req.params.id);                       // vulnerável
  const cam2 = await repo.findOne({ id: req.params.id, condominioId: req.user.condominioId });
  if (!cam2) return res.status(404).type("application/problem+json").send({ title: "Não encontrado", status: 404 });
});
```

**JWT**
```ts
jwt.decode(token);                                                     // não valida assinatura
jwt.verify(token, SECRET, { algorithms: ["HS256"], audience: "api", issuer: "auth" });
```

**Command injection**
```ts
exec(`ffmpeg -i ${url} out.mp4`);                                      // vulnerável
execFile("ffmpeg", ["-rtsp_transport", "tcp", "-i", url, "out.mp4"], { timeout: 30_000 });
```

**XSS no cliente**
```tsx
<div dangerouslySetInnerHTML={{ __html: comentario }} />               // vulnerável
<div dangerouslySetInnerHTML={{ __html: DOMPurify.sanitize(comentario) }} />
```

**N+1 (Prisma / TypeORM)**
```ts
for (const c of await prisma.condominio.findMany()) await prisma.camera.count({ where: { condominioId: c.id } });
await prisma.camera.groupBy({ by: ["condominioId"], _count: true });  // 1 query
repo.find({ relations: { cameras: true } });                          // TypeORM eager por consulta
```

**Teste de caso de uso com repositório fake (vitest/jest, sem banco)**
```ts
class FakeCameraRepo implements CameraRepository {
  private itens = new Map<string, Camera>();
  async save(c: Camera) { this.itens.set(c.id, c); }
  async findById(id: string, condominioId: string) {
    const c = this.itens.get(id);
    return c && c.condominioId === condominioId ? c : null;
  }
}
it("não retorna câmera de outro condomínio", async () => {
  const repo = new FakeCameraRepo();
  await repo.save(camera({ id: "1", condominioId: "B" }));
  await expect(new ObterCamera(repo).executar({ id: "1", condominioId: "A" })).rejects.toThrow(CameraNaoEncontrada);
});
```

**Teste de rota (supertest) com dependência mockada**
```ts
vi.mock("../src/infra/camera-repo", () => ({ cameraRepo: new FakeCameraRepo() }));
const res = await request(app).get("/v1/cameras/999").set("Authorization", `Bearer ${tokenDe({ sub: "1" })}`);
expect(res.status).toBe(404);
expect(res.headers["content-type"]).toMatch(/problem\+json/);
```

**Mock de driver para testar o próprio adapter (sem banco)**
```ts
const query = vi.fn().mockResolvedValue({ rows: [{ id: "1", nome: "Portaria", condominio_id: "A" }] });
const repo = new PgCameraRepo({ query } as unknown as Pool);
expect(await repo.findById("1", "A")).toEqual(new Camera("1", "Portaria", "A"));
expect(query).toHaveBeenCalledWith(expect.stringContaining("condominio_id = $2"), ["1", "A"]);
```

## Java / Spring

**SQL injection**
```java
em.createQuery("SELECT c FROM Camera c WHERE c.nome = '" + nome + "'");              // vulnerável
em.createQuery("SELECT c FROM Camera c WHERE c.nome = :n", Camera.class).setParameter("n", nome);
@Query("SELECT c FROM Camera c WHERE c.nome = :nome") List<Camera> porNome(@Param("nome") String nome);
```

**IDOR**
```java
@GetMapping("/cameras/{id}")
CameraDto get(@PathVariable Long id, @AuthenticationPrincipal Usuario u) {
  return repo.findById(id).map(CameraDto::of).orElseThrow();                          // vulnerável
  // correto: repo.findByIdAndCondominioId(id, u.condominioId()).orElseThrow(NaoEncontrado::new);
}
```

**Mass assignment**
```java
@PostMapping("/cameras") Camera criar(@RequestBody Camera entity) { return repo.save(entity); } // entidade JPA exposta
@PostMapping("/cameras") CameraDto criar(@Valid @RequestBody NovaCameraRequest req) { ... }      // DTO com campos permitidos
```

**Erros RFC 9457**
```java
@ExceptionHandler(NaoEncontrado.class)
ProblemDetail naoEncontrado(NaoEncontrado e) { return ProblemDetail.forStatusAndDetail(HttpStatus.NOT_FOUND, e.getMessage()); }
// spring.mvc.problemdetails.enabled=true
```

**N+1 (JPA)**
```java
for (Condominio c : condominioRepo.findAll()) c.getCameras().size();                 // LAZY: 1 + N
@EntityGraph(attributePaths = "cameras") List<Condominio> findAll();                // 1 query
```

**Teste de caso de uso com fake e de controller com mock (JUnit 5 + Mockito, sem banco)**
```java
class FakeCameraRepository implements CameraRepository { private final Map<Long, Camera> db = new HashMap<>(); /* ... */ }

@WebMvcTest(CameraController.class)
class CameraControllerTest {
  @Autowired MockMvc mvc;
  @MockitoBean ObterCamera obterCamera;   // Spring Boot 3.4+; antes: @MockBean
  @Test void outroCondominioRetorna404() throws Exception {
    when(obterCamera.executar(any())).thenThrow(new NaoEncontrado("camera"));
    mvc.perform(get("/v1/cameras/1").with(jwt()))
       .andExpect(status().isNotFound())
       .andExpect(content().contentTypeCompatibleWith("application/problem+json"));
  }
}
```
Não use `@DataJpaTest`, `@SpringBootTest` com datasource real nem Testcontainers: acessam banco.
