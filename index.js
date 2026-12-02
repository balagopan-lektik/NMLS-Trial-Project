import express from "express";
import bodyParser from "body-parser";
import pg from "pg";
import bcrypt from "bcrypt";


const app = express();
const port = 3000;
const saltRounds = 10;

const db=new pg.Client({
  user: "postgres",
  host: "localhost",
  database: "lektik_onboarding_1",
  password: "2(0)B@l@gop@n",
  port: 5432,
})

await db.connect();

app.use(bodyParser.urlencoded({ extended: true }));
app.use(express.static("public"));

app.get("/", (req, res) => {
  // res.render("home.ejs");
  res.render("login.ejs", { error: null });
});

app.get("/register", (req, res) => {
  res.render("register.ejs");
  
});

app.post("/register", async (req, res) => {
  let role=req.body.role
  let username=req.body.username
  let password=req.body.password

  bcrypt.hash(password, saltRounds, async(err, hash) => {
    if (err) {
      console.log('Cannot hash password', err);
      return res.status(500).send("Error hashing password");
    } else {
        const result = await db.query("INSERT INTO users (username_, password_, role) VALUES ($1, $2, $3)", [username, hash, role]);
    }
  res.redirect("/");
});
});

app.post("/login", async (req, res) => {
  const username = req.body.username;
  const password = req.body.password;

  const result = await db.query(
    "SELECT username_, password_, role FROM users WHERE username_ = $1",
    [username]
  );
  const user = result.rows[0];

  if (!user || !(await bcrypt.compare(password, user.password_))) {
    return res.status(401).render("login.ejs", {
      error: "Invalid username or password",
    });
  }

  res.render("loggedin.ejs", { user_role: user.role });
});


app.listen(port, () => {
  console.log(`Server running on port ${port}`);
});

