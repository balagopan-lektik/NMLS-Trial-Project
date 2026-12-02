import express from "express";
import bodyParser from "body-parser";
import pg from "pg";
import bcrypt from "bcrypt";


const app = express();
const port = 3000;
let login_data = [];
const saltRounds = 10;

const db=new pg.Client({
  user: "postgres",
  host: "localhost",
  database: "lektik_onboarding_1",
  password: "2(0)B@l@gop@n",
  port: 5432,
})

await db.connect();

console.log(login_data);

app.use(bodyParser.urlencoded({ extended: true }));
app.use(express.static("public"));

app.get("/", (req, res) => {
  // res.render("home.ejs");
  res.render("login.ejs");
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
  const result = await db.query("SELECT * FROM users");
  login_data = result.rows;
  

  db.end();
  const username = req.body.username;
  const password = req.body.password;

  let role = null;
  for (let i = 0; i < login_data.length; i++) {
    await bcrypt.compare(password, login_data[i].password_, (err, isMatch) => {
      if (err) {
        console.log('Error comparing passwords', err);
      } else {
        if (isMatch) {
          if (login_data[i].username_ === username) {
            role = login_data[i].role;
            break;
    }}}
  });
  
  if (role) {
  console.log(login_data.username_, login_data.password_);
  res.render("loggedin.ejs", { user_role: role });
  }else {
    console.log("Invalid username or password");
  }
});


app.listen(port, () => {
  console.log(`Server running on port ${port}`);
});

