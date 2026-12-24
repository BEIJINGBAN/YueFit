package main

import (
	"crypto/pbkdf2"
	"crypto/rand"
	"crypto/sha256"
	"crypto/subtle"
	"embed"
	"encoding/json"
	"errors"
	"flag"
	"io"
	"io/fs"
	"log"
	"net/http"
	"os"
	"regexp"
	"slices"
	"strings"
	"sync"
	"time"
)

//go:embed web seed.json
var files embed.FS

type Plan struct {
	Version int        `json:"version"`
	Base    string     `json:"base"`
	Kind    int        `json:"kind"`
	Plans   []Template `json:"plans"`
}
type Template struct {
	Title string     `json:"title"`
	Note  string     `json:"note"`
	Tags  []string   `json:"tags"`
	Rows  []Exercise `json:"rows"`
}
type Exercise struct {
	ID      string   `json:"id"`
	Name    string   `json:"name"`
	T       string   `json:"t"`
	Unit    string   `json:"unit"`
	Sets    []int    `json:"sets"`
	Reps    []int    `json:"reps"`
	Minutes []int    `json:"minutes"`
	Side    bool     `json:"side"`
	Grade   *int     `json:"grade"`
	Speed   *float64 `json:"speed"`
	Level   *int     `json:"level"`
	Warm    []Warmup `json:"warm"`
	Enabled bool     `json:"enabled"`
	Device  string   `json:"device"`
	Memo    string   `json:"memo"`
}
type Warmup struct {
	Load  string `json:"load"`
	Count []int  `json:"count"`
	Side  bool   `json:"side"`
}

var id = regexp.MustCompile("^[0-9][0-9-]{0,40}$")

func span(a []int, n int) bool { return len(a) == 2 && a[0] > 0 && a[0] <= a[1] && a[1] <= n }
func valid(p Plan) bool {
	_, e := time.Parse("2006-01-02", p.Base)
	if e != nil || p.Kind < 0 || p.Kind > 2 || len(p.Plans) != 3 || p.Version < 1 {
		return false
	}
	seen := map[string]bool{}
	for _, t := range p.Plans {
		if strings.TrimSpace(t.Title) == "" || len(t.Rows) < 1 || len(t.Rows) > 80 || t.Tags == nil {
			return false
		}
		for _, g := range t.Tags {
			if !slices.Contains(strings.Fields("胸 中上背 背 肩 腿 臀 核心"), g) {
				return false
			}
		}
		for _, r := range t.Rows {
			if !id.MatchString(r.ID) || seen[r.ID] || strings.TrimSpace(r.Name) == "" || !span(r.Sets, 15) || !span(r.Reps, 100) || !span(r.Minutes, 180) || r.Warm == nil || len(r.Warm) > 20 || r.Enabled && len(r.Warm) == 0 {
				return false
			}
			seen[r.ID] = true
			if (r.T != "力量" && r.T != "有氧") || (r.Unit != "分钟" && (r.Unit != "组" || r.T == "有氧")) || !slices.Contains(strings.Fields("跑步机 爬楼机 自行车 椭圆机 划船机 自由有氧"), r.Device) {
				return false
			}
			if r.Grade != nil && (*r.Grade < 0 || *r.Grade > 40) || r.Speed != nil && (*r.Speed < 0 || *r.Speed > 30) || r.Level != nil && (*r.Level < 0 || *r.Level > 50) {
				return false
			}
			for _, w := range r.Warm {
				if !span(w.Count, 60) || !slices.Contains(strings.Fields("自重 很轻重量 轻重量 中等重量 轻哑铃 高辅助重量 第一组轻重量 自重轻做"), w.Load) {
					return false
				}
			}
		}
	}
	return true
}
func write(path string, v any) error {
	f, e := os.CreateTemp("data", ".temp-")
	if e != nil {
		return e
	}
	defer os.Remove(f.Name())
	enc := json.NewEncoder(f)
	enc.SetIndent("", "  ")
	e = enc.Encode(v)
	if e == nil {
		e = f.Sync()
	}
	err := f.Close()
	if e != nil {
		return e
	}
	if err != nil {
		return err
	}
	return os.Rename(f.Name(), path)
}

type Auth struct {
	Salt string
	Hash []byte
}

func derive(password, salt string) []byte {
	b, e := pbkdf2.Key(sha256.New, password, []byte(salt), 600000, 32)
	if e != nil {
		panic(e)
	}
	return b
}
func must(e error) {
	if e != nil {
		log.Fatal(e)
	}
}
func main() {
	addr := flag.String("listen", "127.0.0.1:8787", "listen address")
	reset := flag.Bool("passwd", false, "read a new admin password from stdin")
	flag.Parse()
	must(os.MkdirAll("data", 0700))
	var auth Auth
	b, e := os.ReadFile("data/auth.json")
	if *reset || errors.Is(e, os.ErrNotExist) {
		pass := "admin123"
		if *reset {
			b, e = io.ReadAll(io.LimitReader(os.Stdin, 513))
			must(e)
			pass = strings.TrimSpace(string(b))
			if len(pass) < 12 || len(pass) > 512 {
				log.Fatal("use 12 to 512 bytes")
			}
		}
		auth.Salt = rand.Text()
		auth.Hash = derive(pass, auth.Salt)
		must(write("data/auth.json", auth))
		if *reset {
			log.Print("password saved; restart server")
			return
		}
	} else {
		must(e)
		must(json.Unmarshal(b, &auth))
		if len(auth.Hash) != 32 || len(auth.Salt) < 16 {
			log.Fatal("invalid auth file")
		}
	}
	var p Plan
	const path = "data/plan.json"
	b, e = os.ReadFile(path)
	if errors.Is(e, os.ErrNotExist) {
		b, e = files.ReadFile("seed.json")
		must(e)
		must(json.Unmarshal(b, &p.Plans))
		p.Version = 1
		p.Base = time.Now().In(time.FixedZone("CST", 8*3600)).Format(time.DateOnly)
		if !valid(p) {
			log.Fatal("invalid seed")
		}
		must(write(path, p))
	} else {
		must(e)
		must(json.Unmarshal(b, &p))
		if !valid(p) {
			log.Fatal("invalid plan.json")
		}
	}
	var mu, am sync.Mutex
	sessions := map[string]time.Time{}
	var attempts []time.Time
	ok := func(r *http.Request) bool {
		am.Lock()
		defer am.Unlock()
		c, e := r.Cookie("yf_session")
		return e == nil && sessions[c.Value].After(time.Now())
	}
	mux := http.NewServeMux()
	mux.HandleFunc("GET /api/plan", func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		out := p
		mu.Unlock()
		json.NewEncoder(w).Encode(out)
	})
	mux.HandleFunc("POST /api/admin/login", func(w http.ResponseWriter, r *http.Request) {
		var req struct{ User, Password string }
		if json.NewDecoder(http.MaxBytesReader(w, r.Body, 4096)).Decode(&req) != nil {
			http.Error(w, "登录参数错误", 400)
			return
		}
		am.Lock()
		now := time.Now()
		for k, v := range sessions {
			if now.After(v) {
				delete(sessions, k)
			}
		}
		for len(attempts) > 0 && now.Sub(attempts[0]) > time.Minute {
			attempts = attempts[1:]
		}
		if len(attempts) >= 10 {
			am.Unlock()
			http.Error(w, "登录过于频繁，请稍后再试", 429)
			return
		}
		attempts = append(attempts, now)
		am.Unlock()
		if subtle.ConstantTimeCompare(derive(req.Password, auth.Salt), auth.Hash) != 1 || req.User != "admin" {
			http.Error(w, "账号或密码不正确", 401)
			return
		}
		token := rand.Text()
		am.Lock()
		sessions[token] = now.Add(time.Hour)
		am.Unlock()
		http.SetCookie(w, &http.Cookie{Name: "yf_session", Value: token, Path: "/api/", HttpOnly: true, Secure: r.TLS != nil || r.Header.Get("X-Forwarded-Proto") == "https", SameSite: http.SameSiteStrictMode, MaxAge: 3600})
		io.WriteString(w, "{}")
	})
	mux.HandleFunc("POST /api/admin/logout", func(w http.ResponseWriter, r *http.Request) {
		if c, e := r.Cookie("yf_session"); e == nil {
			am.Lock()
			delete(sessions, c.Value)
			am.Unlock()
		}
		http.SetCookie(w, &http.Cookie{Name: "yf_session", Path: "/api/", HttpOnly: true, MaxAge: -1})
		io.WriteString(w, "{}")
	})
	mux.HandleFunc("PUT /api/plan", func(w http.ResponseWriter, r *http.Request) {
		if !ok(r) {
			http.Error(w, "请重新登录", 401)
			return
		}
		var next Plan
		dec := json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<20))
		dec.DisallowUnknownFields()
		if dec.Decode(&next) != nil || dec.Decode(new(any)) != io.EOF || !valid(next) {
			http.Error(w, "计划数据格式错误，请检查动作和训练参数", 400)
			return
		}
		mu.Lock()
		if p.Version != next.Version {
			mu.Unlock()
			http.Error(w, "计划已被其他设备更新，请退出管理并刷新后重试", 409)
			return
		}
		next.Version++
		err := write("data/plan.bak.json", p)
		if err == nil {
			err = write(path, next)
		}
		if err == nil {
			p = next
		}
		mu.Unlock()
		if err != nil {
			log.Print(err)
			http.Error(w, "保存失败，请检查数据目录", 500)
			return
		}
		json.NewEncoder(w).Encode(next)
	})
	web, e := fs.Sub(files, "web")
	must(e)
	mux.Handle("GET /", http.FileServerFS(web))
	handler := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("X-Content-Type-Options", "nosniff")
		w.Header().Set("X-Frame-Options", "DENY")
		w.Header().Set("Cache-Control", "no-cache")
		if strings.HasPrefix(r.URL.Path, "/api/") {
			w.Header().Set("Cache-Control", "no-store")
			w.Header().Set("Content-Type", "application/json")
			if r.Method != "GET" && r.Header.Get("X-YueFit") != "1" {
				http.Error(w, "请求无效", 403)
				return
			}
		}
		mux.ServeHTTP(w, r)
	})
	log.Printf("YueFit http://%s", *addr)
	server := http.Server{Addr: *addr, Handler: handler, ReadTimeout: 10 * time.Second, WriteTimeout: 20 * time.Second, IdleTimeout: 60 * time.Second}
	must(server.ListenAndServe())
}
